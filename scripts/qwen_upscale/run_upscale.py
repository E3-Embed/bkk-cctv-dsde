"""Run the Qwen 2509 UPSCALE workflow locally on one CCTV frame."""
import argparse
import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
PROJECT = REPO.parent
COMFY = Path(os.environ.get("QWEN_COMFYUI_DIR", PROJECT / "tmp/qwen-upscale/ComfyUI")).resolve()
MODEL_NAMES = {
    "unet": "Qwen-Image-Edit-2509-Q3_K_M.gguf",
    "clip": "Qwen_Qwen2.5-VL-7B-Instruct-Q4_K_M.gguf",
    "vision": "mmproj-Qwen_Qwen2.5-VL-7B-Instruct-bf16.gguf",
    "vae": "qwen_image_vae.safetensors",
    "a": "qwen-edit-enhance_64-v3_000001000.safetensors",
    "b": "qwen-edit-enhance_000004250.safetensors",
    "lightning_4": "Qwen-Image-Edit-2509-Lightning-4steps-V1.0-fp32.safetensors",
    "lightning_8": "Qwen-Image-Edit-2509-Lightning-8steps-V1.0-fp32.safetensors",
}
DEFAULT_IMAGE = (
    PROJECT / "cctv_label_600_2026-11-25/images/test/cam1815_20260831_164044.jpg"
)
PROMPT = (
    "Enhance image quality. This is a fixed CCTV photograph of a street in Bangkok, "
    "with an elevated rail line running diagonally through the frame, high-rise buildings, "
    "and small cars and motorcycles on the road below near a crossing. "
    "Reduce compression artifacts and improve local clarity. "
    "Preserve the camera angle, road layout, all existing vehicles, their shapes, "
    "positions, and colors. Keep the scene and vehicle count identical."
)


def workflow(filename, width, height, steps=8):
    def node(class_type, **inputs):
        return {"class_type": class_type, "inputs": inputs}

    return {
        "1": node("LoadImage", image=filename),
        "2": node("ImageScale", image=["1", 0], upscale_method="bicubic",
                  width=width, height=height, crop="disabled"),
        "3": node("VAELoader", vae_name=MODEL_NAMES["vae"]),
        "4": node("VAEEncode", pixels=["2", 0], vae=["3", 0]),
        "5": node("CLIPLoaderGGUF", clip_name=MODEL_NAMES["clip"], type="qwen_image"),
        "6": node("TextEncodeQwenImageEditPlus", clip=["5", 0], prompt=PROMPT),
        "7": node("TextEncodeQwenImageEditPlus", clip=["5", 0],
                  prompt="Bokeh, blur, background blur"),
        "8": node("ReferenceLatent", conditioning=["6", 0], latent=["4", 0]),
        "9": node("ReferenceLatent", conditioning=["7", 0], latent=["4", 0]),
        "10": node("UnetLoaderGGUF", unet_name=MODEL_NAMES["unet"]),
        "11": node("LoraLoaderModelOnly", model=["10", 0],
                   lora_name=MODEL_NAMES["a"], strength_model=1.0),
        "12": node("LoraLoaderModelOnly", model=["11", 0],
                   lora_name=MODEL_NAMES["b"], strength_model=1.0),
        "13": node("LoraLoaderModelOnly", model=["12", 0],
                   lora_name=MODEL_NAMES[f"lightning_{steps}"], strength_model=1.0),
        "14": node("ModelSamplingAuraFlow", model=["13", 0], shift=0.08),
        "15": node("KSampler", model=["14", 0], positive=["8", 0],
                   negative=["9", 0], latent_image=["4", 0], seed=0, steps=steps,
                   cfg=1.0, sampler_name="lcm", scheduler="beta", denoise=1.0),
        "16": node("VAEDecode", samples=["15", 0], vae=["3", 0]),
        "17": node("SaveImage", images=["16", 0], filename_prefix="qwen_2x"),
    }


async def make_executor(in_directory, output):
    import execution
    import folder_paths
    import nodes
    import torch

    folder_paths.set_input_directory(str(in_directory))
    folder_paths.set_output_directory(str(output))
    for extension in ("nodes_qwen.py", "nodes_edit_model.py", "nodes_model_advanced.py"):
        loaded = await nodes.load_custom_node(
            str(COMFY / "comfy_extras" / extension), module_parent="comfy_extras"
        )
        if not loaded:
            raise RuntimeError(f"Could not load {extension}")
    if not await nodes.load_custom_node(str(COMFY / "custom_nodes/ComfyUI-GGUF")):
        raise RuntimeError("Could not load the ComfyUI GGUF extension")
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable")
    device = torch.cuda.get_device_name()
    free_gib = torch.cuda.mem_get_info()[0] / (1024 ** 3)
    print(f"GPU: {device}, {free_gib:.2f} GiB free", flush=True)
    executor = execution.PromptExecutor(
        SimpleNamespace(client_id=None, sockets_metadata={}, send_sync=lambda *_: None),
        cache_type=execution.CacheType.CLASSIC, cache_args={"ram": 0},
    )
    return executor, device


async def execute_graph(executor, graph, prompt_id, validate_only=False):
    import execution

    valid, error, outputs, node_errors = await execution.validate_prompt(prompt_id, graph, None)
    if not valid:
        raise RuntimeError(json.dumps({"error": error, "nodes": node_errors}, indent=2))
    if validate_only:
        return
    start = time.perf_counter()
    await executor.execute_async(graph, prompt_id, execute_outputs=outputs)
    elapsed = time.perf_counter() - start
    if not executor.success or "17" not in executor.history_result["outputs"]:
        event, details = executor.status_messages[-1]
        raise RuntimeError(f"Qwen execution failed ({event}): {details.get('exception_message', '')}")
    result = executor.history_result["outputs"]["17"]["images"][0]["filename"]
    return result, elapsed


async def run(graph, image, output, validate_only):
    executor, device = await make_executor(image.parent, output)
    result = await execute_graph(executor, graph, "qwen_2x", validate_only)
    if result is None:
        print("Workflow validated", flush=True)
        return
    result, elapsed = result
    with Image.open(output / result) as upscaled:
        expected = (graph["2"]["inputs"]["width"], graph["2"]["inputs"]["height"])
        if upscaled.size != expected:
            raise RuntimeError(f"Unexpected output size {upscaled.size}, wanted {expected}")
    (output / "run.json").write_text(json.dumps({
        "image": image.name, "result": result, "device": device,
        "seconds_including_model_load": elapsed, "width": expected[0],
        "height": expected[1], "base": MODEL_NAMES["unet"],
        "steps": graph["15"]["inputs"]["steps"], "lightning": graph["13"]["inputs"]["lora_name"],
    }, indent=2), encoding="utf-8")
    print(f"Saved {result} in {elapsed:.1f} seconds", flush=True)


def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--image", type=Path, default=DEFAULT_IMAGE)
    parser.add_argument("--output", type=Path, default=PROJECT / "output/qwen_upscale_1815")
    parser.add_argument("--steps", type=int, choices=(4, 8), default=8)
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args()
    image = args.image.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with Image.open(image) as source:
        if source.width % 4 or source.height % 4:
            raise ValueError("Both source dimensions must be divisible by four")
        graph = workflow(image.name, source.width * 2, source.height * 2, args.steps)
    (output / "workflow_api.json").write_text(json.dumps(graph, indent=2), encoding="utf-8")

    configure_runtime()
    asyncio.run(run(graph, image, output, args.validate_only))


def configure_runtime():
    if not (COMFY / "nodes.py").is_file():
        raise FileNotFoundError(f"ComfyUI not found at {COMFY}. Set QWEN_COMFYUI_DIR.")
    sys.argv = [sys.argv[0], "--lowvram", "--reserve-vram", "1.5", "--disable-pinned-memory"]
    sys.path.insert(0, str(COMFY))
    import comfy.options
    comfy.options.enable_args_parsing()
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


if __name__ == "__main__":
    main()

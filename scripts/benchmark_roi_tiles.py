"""Fresh paired control/selective motorcycle crops; ROI geometry only chooses crops."""
import argparse
import json
import os
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import pandas as pd
import torch
from sahi.postprocess.combine import GreedyNMMPostprocess
from sahi.prediction import ObjectPrediction

from benchmark_sahi import write_motorcycle_diagnostics
from benchmark_sr import ROOT
from bkkcctv.vision.evaluation import check_source, evaluate, file_sha256, source_path
from bkkcctv.vision.pipeline import atomic_csv, atomic_json, load_inputs, run_pipeline, yolo_detector
from bkkcctv.vision.quality import read_image


def tiles(polygon, h, w):
    mask = np.zeros((h, w), np.uint8)
    cv2.fillPoly(mask, [np.rint(np.asarray(polygon) * [w-1, h-1]).astype(np.int32)], 1)
    yy, xx = np.where(mask)
    top, bottom = yy.min(), yy.max()
    band = mask[top:top + max(1, int((bottom-top+1)*.25))]
    _, xs = np.where(band)
    lo, hi = xs.min(), xs.max()
    centers = [(lo+hi)/2] if hi-lo < 192 else [lo+(hi-lo)*.25, lo+(hi-lo)*.75]
    result = []
    for cx in centers:
        x = int(np.clip(round(cx-96), 0, max(0, w-192)))
        y = int(np.clip(round(top+(bottom-top)*.125-96), 0, max(0, h-192)))
        box = (x, y, min(w,x+192), min(h,y+192))
        if box not in result:
            result.append(box)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT/'data/evaluation/ab_roi_tiles_2026-11-26')
    args = parser.parse_args()
    out = args.out
    out.mkdir(parents=True, exist_ok=False)
    os.environ['YOLO_CONFIG_DIR'] = str(out.resolve()/'ultralytics')
    inputs = ROOT/'data/evaluation/ab_sr_2026-11-25'
    source = json.loads((inputs/'A/run.json').read_text())
    original = json.loads((ROOT/'data/evaluation/pipeline_v1_2026-11-25/run.json').read_text())
    labels_path = inputs/'ground_truth.json'
    labels = json.loads(labels_path.read_text())
    images = Path(source['images_root'])
    for sample in labels['samples']:
        path = source_path(images, sample['image_path'])
        check_source(sample, path)
        assert file_sha256(path) == labels['images'][sample['image_path']]['image_sha256']
    index, rois, _ = load_inputs(inputs/'image_index.csv', inputs/'rois.json')
    weights = ROOT.parent/'yolo26s.pt'
    assert file_sha256(weights) == source['settings']['model_sha256']
    settings = dict(original['settings'], model=str(weights.resolve()), conf=.15,
                    motorcycle_conf=.15, benchmark_threads=2)
    settings.pop('run_id')
    torch.set_num_threads(2)
    predictor = yolo_detector(weights,.15,640,'cpu',.15)
    merge = GreedyNMMPostprocess(match_threshold=.5,match_metric='IOS',class_agnostic=False)

    def infer(image, polygon, variant):
        boxes = predictor(image)
        crops = tiles(polygon,*image.shape[:2]) if variant == 'B' else []
        if crops:
            nonmoto = [b for b in boxes if b['class_id'] != 3]
            moto = [ObjectPrediction(bbox=b['xyxy'],category_id=3,score=b['confidence']) for b in boxes if b['class_id']==3]
            for x,y,r,b in crops:
                for box in predictor(image[y:b,x:r]):
                    if box['class_id']==3:
                        x1,y1,x2,y2=box['xyxy']
                        moto.append(ObjectPrediction(bbox=[x+x1,y+y1,x+x2,y+y2],category_id=3,score=box['confidence']))
            boxes = nonmoto + [dict(class_id=3,confidence=p.score.value,xyxy=p.bbox.to_xyxy()) for p in (merge(moto) if moto else [])]
        return boxes,crops

    warm = read_image(images/index.iloc[0].image_path)
    summary=[]
    errors={}
    for variant in ['A','B']:
        for _ in range(3):
            infer(warm,rois[str(index.iloc[0].camera_id)]['polygon'],variant)
        torch.set_num_threads(2)  # Ultralytics may reset this during model initialization.
        rows=iter(index.itertuples(index=False))
        timings=[]
        def timed(image):
            row=next(rows)
            start=perf_counter()
            boxes,crops=infer(image,rois[str(row.camera_id)]['polygon'],variant)
            timings.append(dict(image_path=row.image_path,inference_ms=(perf_counter()-start)*1000,
                                yolo_calls=1+len(crops),crops=json.dumps(crops),threads=torch.get_num_threads()))
            return boxes
        folder=out/variant
        run_pipeline(images_root=images,index_path=inputs/'image_index.csv',roi_path=inputs/'rois.json',
                     output=folder,settings=dict(settings,variant=variant,crop_policy='top_quarter_ROI_192px_1or2',
                     merge='motorcycle-only class-aware GreedyNMM IOS .5'),detector=timed)
        frame=pd.read_csv(folder/'image_cv.csv')
        assert len(timings)==len(frame)==100 and frame.processing_status.eq('done').all()
        assert frame.image_path.tolist()==[t['image_path'] for t in timings]
        timing=pd.DataFrame(timings)
        atomic_csv(timing,folder/'timings.csv')
        metrics=evaluate(folder,labels_path,folder/'evaluation')
        assert metrics['evaluated_images']==99
        moto=metrics['detection_metrics']['motorcycle']
        summary.append(dict(variant=variant,**metrics['count_metrics']['total'],motorcycle_precision=moto['precision'],
             motorcycle_recall=moto['recall'],motorcycle_tp=moto['tp'],motorcycle_fp=moto['fp'],
             mean_ms=timing.inference_ms.mean(),p95_ms=timing.inference_ms.quantile(.95),
             total_yolo_calls=int(timing.yolo_calls.sum()),threads=sorted(timing.threads.unique().tolist())))
        errors[variant]=pd.read_csv(folder/'evaluation/per_image.csv').set_index('image_path').error_total.sort_index()
        print(summary[-1],flush=True)
    a,b=errors['A'],errors['B']
    assert a.index.equals(b.index)
    delta=b.abs()-a.abs()
    draws=np.random.default_rng(42).choice(delta.to_numpy(),(10000,len(delta)))
    atomic_csv(pd.DataFrame(summary),out/'comparison.csv')
    atomic_csv(pd.DataFrame(dict(error_A=a,error_B=b,delta_abs_error=delta)).reset_index(),out/'paired.csv')
    atomic_json(out/'paired_summary.json',dict(delta_mae=delta.mean(),ci95=np.quantile(draws.mean(axis=1),[.025,.975]).tolist(),
                 improved=int((delta<0).sum()),equal=int((delta==0).sum()),worse=int((delta>0).sum())))
    write_motorcycle_diagnostics(out,labels)


if __name__=='__main__':
    assert len(tiles([[0,0],[1,0],[1,1],[0,1]],360,640))==2
    main()

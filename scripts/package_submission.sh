#!/usr/bin/env bash
# รวม source code สำหรับอัปโหลด Google Drive -> dist/bkk-cctv-dsde-source.zip
#
#   bash scripts/package_submission.sh            # จาก commit ปัจจุบัน (HEAD)
#   bash scripts/package_submission.sh main       # หรือระบุ branch / tag / commit
#
# ใช้ git archive จึงมีเฉพาะไฟล์ที่ commit ไว้: ไม่มีภาพ CCTV (*.jpg), node_modules, .next,
# data/interim และไฟล์ในเครื่องที่ไม่ได้ track ส่วน data/raw/ ใน git มีแค่ cctv_info.csv,
# image_index และ cache ของ API (~6.5 MB ไม่มีภาพ) ซึ่ง `make pipeline` ต้องใช้ จึงรวมไว้
set -euo pipefail

ref="${1:-HEAD}"
root="$(git rev-parse --show-toplevel)"
out="$root/dist/bkk-cctv-dsde-source.zip"
commit="$(git -C "$root" rev-parse --short "$ref")"

if [ "$ref" = "HEAD" ] && ! git -C "$root" diff --quiet HEAD --; then
  echo "คำเตือน: มีไฟล์ที่แก้แต่ยังไม่ commit ซึ่งจะไม่อยู่ใน zip" >&2
fi

mkdir -p "$root/dist"
rm -f "$out"
git -C "$root" archive --format=zip --prefix=bkk-cctv-dsde/ -o "$out" "$ref"

# ตรวจว่าไม่มีไฟล์ที่ไม่ควรส่งหลุดเข้าไป
if unzip -Z1 "$out" | grep -E '\.(jpe?g)$|/node_modules/|/\.next/|^bkk-cctv-dsde/data/interim/' >/dev/null; then
  echo "ผิดพลาด: พบภาพหรือไฟล์ build ใน zip" >&2
  exit 1
fi

files="$(unzip -Z1 "$out" | grep -vc '/$')"
size="$(du -h "$out" | cut -f1)"
echo "สร้าง ${out#$root/} จาก commit $commit: $files ไฟล์, $size"

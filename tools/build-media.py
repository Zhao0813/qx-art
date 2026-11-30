#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""母版 PNG -> WebP + 卡内图录 manifest。

扫描卡项目的 素材/ 目录，把立绘与头像转成规格化的 WebP，写出该卡的 manifest.json，
并维护仓库根的 cards.json 索引。

用法：
    python tools/build-media.py --card qunxing-zhixia --title "群星之下" --src "D:/huancun/写卡/群星之下/素材"

命名约定（脚本靠它自动识别，不需要手写映射）：
    立绘/<势力>/<id>_<中文名>_立绘_v<版本>.png
    头像/<势力>/<id>_<中文名>_头像_v<版本>.png

输出：
    <repo>/<slug>/portrait/<id>_v<版本>.webp
    <repo>/<slug>/face/<id>_v<版本>.webp
    <repo>/<slug>/manifest.json
    <repo>/cards.json
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    sys.exit("需要 Pillow：python -m pip install pillow")

sys.stdout.reconfigure(encoding="utf-8")

NAME_RE = re.compile(r"^(?P<id>[a-z]{2,}-\d+)_(?P<name>.+?)_(?P<kind>立绘|头像)_v(?P<ver>\d+)\.png$", re.I)
TZ = timezone(timedelta(hours=8))


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="母版 PNG -> WebP + manifest")
    p.add_argument("--card", required=True, help="卡 slug，同时是仓库里的目录名")
    p.add_argument("--title", default="", help="中文卡名，写进 manifest 便于人读")
    p.add_argument("--src", required=True, help="卡项目的 素材/ 目录")
    p.add_argument("--repo", default=str(Path(__file__).resolve().parent.parent), help="仓库根目录")
    p.add_argument("--portrait-width", type=int, default=768, help="立绘目标宽（等比缩放）")
    p.add_argument("--face-size", type=int, default=256, help="头像目标边长（正方形裁切后缩放）")
    p.add_argument("--quality", type=int, default=82, help="WebP 质量")
    p.add_argument("--force", action="store_true", help="忽略缓存，全部重转")
    p.add_argument("--dry-run", action="store_true", help="只报告，不写文件")
    return p.parse_args()


def scan(src: Path) -> dict[str, dict]:
    """扫描素材目录，按角色 ID 归并立绘与头像。"""
    roles: dict[str, dict] = {}
    for kind_dir, kind in (("立绘", "portrait"), ("头像", "face")):
        root = src / kind_dir
        if not root.is_dir():
            continue
        for png in sorted(root.rglob("*.png")):
            m = NAME_RE.match(png.name)
            if not m:
                print(f"  [跳过] 文件名不符约定: {png.relative_to(src)}")
                continue
            rid = m.group("id").lower()
            ver = int(m.group("ver"))
            faction = png.parent.name
            slot = roles.setdefault(rid, {"id": rid, "name": m.group("name"), "faction": faction})
            key = "p" if kind == "portrait" else "f"
            if key in slot and slot[key]["ver"] >= ver:
                continue
            slot[key] = {"src": png, "ver": ver}
            if slot.get("name") != m.group("name"):
                print(f"  [注意] {rid} 的中文名不一致：{slot.get('name')} / {m.group('name')}")
    return roles


def convert(img_path: Path, out_path: Path, *, kind: str, args: argparse.Namespace) -> tuple[int, int, int, bool]:
    """返回 (宽, 高, 字节数, 是否真的写了)。"""
    if not args.force and out_path.exists() and out_path.stat().st_mtime >= img_path.stat().st_mtime:
        with Image.open(out_path) as im:
            return im.width, im.height, out_path.stat().st_size, False

    with Image.open(img_path) as im:
        im = im.convert("RGB")
        if kind == "portrait":
            w = args.portrait_width
            h = round(im.height * w / im.width)
            im = im.resize((w, h), Image.LANCZOS)
        else:
            size = args.face_size
            side = min(im.width, im.height)
            left = (im.width - side) // 2
            top = (im.height - side) // 2
            im = im.crop((left, top, left + side, top + side)).resize((size, size), Image.LANCZOS)
        if args.dry_run:
            return im.width, im.height, 0, False
        out_path.parent.mkdir(parents=True, exist_ok=True)
        im.save(out_path, "WEBP", quality=args.quality, method=6)
    return im.width, im.height, out_path.stat().st_size, True


def main() -> int:
    args = parse_args()
    src = Path(args.src).resolve()
    repo = Path(args.repo).resolve()
    card_dir = repo / args.card

    if not src.is_dir():
        sys.exit(f"素材目录不存在：{src}")

    print(f"卡：{args.card}　素材：{src}")
    roles = scan(src)
    if not roles:
        sys.exit("没有扫描到任何符合命名约定的 PNG")

    items: dict[str, dict] = {}
    src_total = out_total = 0
    written = skipped = 0

    for rid in sorted(roles):
        slot = roles[rid]
        entry: dict = {"name": slot["name"], "faction": slot["faction"]}
        for key, sub, kind in (("p", "portrait", "portrait"), ("f", "face", "face")):
            if key not in slot:
                print(f"  [缺图] {rid} 没有{'立绘' if key == 'p' else '头像'}")
                continue
            info = slot[key]
            out_name = f"{rid}_v{info['ver']}.webp"
            out_path = card_dir / sub / out_name
            w, h, nbytes, did_write = convert(info["src"], out_path, kind=kind, args=args)
            src_bytes = info["src"].stat().st_size
            src_total += src_bytes
            out_total += nbytes
            written += 1 if did_write else 0
            skipped += 0 if did_write else 1
            entry[key] = f"{sub}/{out_name}"
            entry[f"{key}b"] = nbytes
            entry[f"{key}w"] = w
            entry[f"{key}h"] = h
            entry[f"{key}v"] = info["ver"]
            mark = "写入" if did_write else "跳过"
            ratio = f"{src_bytes / nbytes:.1f}x" if nbytes else "-"
            print(f"  {mark} {out_name:<24} {w}x{h}  {nbytes/1024:7.1f}KB  (母版 {src_bytes/1024:7.1f}KB, {ratio})")
        items[rid] = entry

    manifest = {
        "card": args.title or args.card,
        "slug": args.card,
        "schema": 1,
        "generated": datetime.now(TZ).isoformat(timespec="seconds"),
        "spec": {"portrait": f"{args.portrait_width}w", "face": f"{args.face_size}x{args.face_size}", "quality": args.quality},
        "items": items,
    }

    if not args.dry_run:
        card_dir.mkdir(parents=True, exist_ok=True)
        (card_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        cards_index_path = repo / "cards.json"
        index = {"schema": 1, "cards": {}}
        if cards_index_path.exists():
            try:
                index = json.loads(cards_index_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                print("  [注意] cards.json 解析失败，重建")
        total_bytes = sum(
            v for item in items.values() for k, v in item.items() if k in ("pb", "fb")
        )
        index.setdefault("cards", {})[args.card] = {
            "title": args.title or args.card,
            "roles": len(items),
            "bytes": total_bytes,
            "updated": manifest["generated"],
        }
        cards_index_path.write_text(json.dumps(index, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print()
    print(f"角色 {len(items)} 个　写入 {written} 个文件　跳过 {skipped} 个")
    if out_total:
        print(f"母版合计 {src_total/1024/1024:.2f}MB -> WebP 合计 {out_total/1024/1024:.2f}MB　压缩 {src_total/out_total:.1f}x")
    if args.dry_run:
        print("(dry-run，未写文件)")
    else:
        print(f"manifest: {card_dir / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

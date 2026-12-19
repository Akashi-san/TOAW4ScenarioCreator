"""Archive the declared source files for each saved scenario and map."""

import csv
import hashlib
import html
import json
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def local_files(directory, prefix):
    return [
        dict(
            path=prefix + "/" + f.relative_to(directory).as_posix(),
            local=f.relative_to(ROOT).as_posix(),
        )
        for f in sorted(directory.rglob("*"))
        if f.is_file()
    ]


def beijing_sources():
    rows = local_files(ROOT / "inputs", "inputs")
    vector = json.loads((ROOT / "inputs/free").read_text("utf8"))["tiles"][0]
    for row in rows:
        if row["local"].startswith("inputs/tiles/"):
            z, x, y = Path(row["local"]).stem.split("-")
            template = (
                "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
                if z == "9"
                else vector
            )
            row["url"] = template.format(z=z, x=x, y=y)
    for name in ["Beijing 2.5km.gam", "北京乡镇街道索引.csv", "北京地图说明 v2.md"]:
        rows.append(dict(path="baseline/" + name, local="baseline/" + name))
    return rows


def archive(folder, sources):
    folder = Path(folder).resolve()
    sources = list(sources)
    seen = set()
    for row in sources:
        path = (folder / row["path"]).resolve()
        if not path.is_relative_to(folder) or path in seen or path == folder:
            raise ValueError(row["path"])
        seen.add(path)
        if "local" in row and not (ROOT / row["local"]).resolve().is_relative_to(ROOT):
            raise ValueError(row["local"])
    if not seen:
        raise ValueError("No sources declared")
    folder.mkdir(parents=True, exist_ok=True)

    def collect(row):
        name = row["path"]
        path = folder / name
        source = row.get("url", "")
        local = ROOT / row["local"] if "local" in row else None
        expected = row.get("sha256", "")
        try:
            path.parent.mkdir(exist_ok=True, parents=True)
            if local is not None:
                expected = digest(local)
            if path.is_file() and expected and digest(path) == expected:
                status = "已校验"
            elif local is not None:
                shutil.copyfile(local, path)
                status = "已保存"
            elif os.getenv("ATLAS_OFFLINE") == "1":
                raise ValueError("离线，缺少匹配缓存")
            else:
                import requests

                if not source.startswith("https://"):
                    raise ValueError("需要 HTTPS 来源")
                response = requests.get(
                    source,
                    timeout=(10, 60),
                    headers={
                        "User-Agent": "TOAW4ScenarioCreator-map-archive/1.0 (https://github.com/Akashi-san/TOAW4ScenarioCreator; offline research)"
                    },
                )
                response.raise_for_status()
                data = response.content
                actual = hashlib.sha256(data).hexdigest()
                if not data or (expected and actual != expected):
                    raise ValueError("原件已变化，保留原缓存并等待核对")
                if path.exists() and digest(path) != actual:
                    raise ValueError("已有同名资料，需核对版本")
                path.write_bytes(data)
                status = "已下载"
            actual = digest(path)
            if expected and actual != expected:
                raise ValueError("SHA-256 不一致")
            return [
                name,
                row.get("title", ""),
                source,
                row.get("local", ""),
                path.stat().st_size,
                actual,
                status,
            ]
        except (OSError, ValueError) as exc:
            return [
                name,
                row.get("title", ""),
                source,
                row.get("local", ""),
                "",
                expected,
                "待核对 " + str(exc)[:180],
            ]

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(collect, sources))
    with (folder / "00 来源清单.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "相对路径",
                "说明",
                "原网址",
                "本地输入",
                "字节数",
                "SHA-256（缺失时为预期值）",
                "状态",
            ]
        )
        writer.writerows(results)
    missing = sum(size == "" for _, _, _, _, size, _, _ in results)
    title = html.escape(folder.name)
    page = [
        '<!doctype html><meta charset="utf-8"><title>' + title + "</title>",
        "<style>body{font:16px/1.8 system-ui;margin:3em auto;max-width:980px}a{color:#165d63}li{border-bottom:1px solid #ddd}</style>",
        f'<h1>{title}</h1><a href="00 来源清单.csv">来源清单与 SHA-256</a>',
        f"　共 {len(results)} 项，待核对 {missing} 项<ol>",
    ]
    for name, desc, url, _, size, _, status in results:
        label = html.escape(name)
        if size != "":
            label = f'<a href="{quote(name)}">{label}</a>'
        if url.startswith("https://"):
            label += f'　<a href="{html.escape(url)}">来源</a>'
        page.append(f"<li>{label}　{html.escape(desc)}　{html.escape(status)}</li>")
    (folder / "00 资料索引.html").write_text("\n".join(page) + "</ol>", encoding="utf8")
    print(
        f"{folder}: {len(results) - missing}/{len(results)} sources saved, {missing} pending",
        flush=True,
    )

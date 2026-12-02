"""
reports.json 을 읽어 README.md 를 다시 만듭니다.

- 최신 리포트 앞 6장을 previews/latest-1~6.png 로 렌더링해 미리보기로 표시
- 리포트 목록은 날짜 내림차순(최신이 맨 위)

사용법
  python scripts/build_readme.py

새 리포트 추가(파일 복사 + reports.json 등록 + README 갱신을 한 번에)
  python scripts/build_readme.py add <PDF경로> --date 2026-11-14 --type daily \
      --title "제목" [--subtitle "부제"]

  --type : daily(데일리) / forecast(지수 예측) / quant(퀀트 분석)

필요 패키지: pip install pymupdf
"""
import argparse
import json
import shutil
from datetime import date as _date
from pathlib import Path

import pymupdf  # PyMuPDF

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "reports.json"
README = ROOT / "README.md"
PREVIEW_DIR = ROOT / "previews"
PREVIEW_PAGES = 6

TYPES = {
    "daily": "Daily",
    "forecast": "지수 예측",
    "quant": "퀀트 분석",
}
WEEKDAY = "월화수목금토일"

PAGE_GUIDE = [
    ("p.1", "요약 — 핵심 이슈, 미국·한국 주요 지수, FX·금리·유가, 주요 일정"),
    ("p.2", "목차"),
    ("p.3", "미국증시 (US Market)"),
    ("p.4", "매크로 (Macro)"),
    ("p.5", "한국증시 — 오늘의 전망 및 전일 장 마감 (Korea Market)"),
    ("p.6", "외환·상품·채권 동향 (FX · Commodity · Bond)"),
]


def load():
    return json.loads(DB.read_text(encoding="utf-8")) if DB.exists() else []


def save(items):
    DB.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sort_key(r):
    # 같은 날짜면 daily → forecast → quant 순
    order = list(TYPES).index(r["type"]) if r["type"] in TYPES else 9
    return (r["date"], -order)


def kdate(d):
    y, m, dd = map(int, d.split("-"))
    return f"{d} ({WEEKDAY[_date(y, m, dd).weekday()]})"


def render_preview(pdf_path):
    """최신 리포트 앞 PREVIEW_PAGES 장을 previews/latest-N.png 로 저장하고 파일명 목록 반환"""
    PREVIEW_DIR.mkdir(exist_ok=True)
    for old in PREVIEW_DIR.glob("latest*.png"):
        old.unlink()
    names = []
    with pymupdf.open(pdf_path) as doc:
        for i in range(min(PREVIEW_PAGES, doc.page_count)):
            name = f"latest-{i + 1}.png"
            doc[i].get_pixmap(dpi=110).save(PREVIEW_DIR / name)
            names.append(name)
    return names


def watch_section():
    """tracking/watches.json: 적중 판정이 없는 경계선(대응 규칙)"""
    wp = ROOT / "tracking" / "watches.json"
    if not wp.exists():
        return ""
    ws = json.loads(wp.read_text(encoding="utf-8"))
    if not ws:
        return ""
    out = ["\n**경계선** (예측이 아닌 대응 규칙이라 적중 판정 없음)\n", "| ID | 경계선 | 현재 | 상태 | 재검토 대상 |", "|---|---|---|---|---|"]
    for w in ws:
        out.append(f"| {w['id']} | {w['title']} | {w['now']} | {w['status']} | {', '.join(w['affects'])} |")
    return "\n".join(out) + "\n"


def thesis_section():
    """tracking/status.json(scripts/track_theses.py 결과)이 있으면 전망 추적 섹션을 만듦"""
    st = ROOT / "tracking" / "status.json"
    if not st.exists():
        return []
    rows = [r for r in json.loads(st.read_text(encoding="utf-8")) if not r.get("hidden")]
    if not rows:
        return []
    L = ["## 전망 추적\n",
         "리포트에서 검증 가능한 전망을 골라 **판정 기준을 미리 정해** 등록하고, 이후 실제 주가로 추적합니다. "
         "동일가중 바스켓 기준이며 배당·비용은 반영하지 않습니다. "
         "전망이 바뀌어도 최초 판정 기준과 추적은 유지합니다 → [전망 변경 기록](theses/REVISIONS.md)\n",
         watch_section(),
         "| ID | 전망 | 기준일 | 판정 | 현재 | 상태 |",
         "|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| [{r['id']}](theses/{r['id']}.md) | {r['title']} | {r['baseline'][5:].replace('-', '/')} "
                 f"| {r['judge_date']} | {r['now']} | {r['status']} |")
    L.append("")
    imgs = " ".join(f'<a href="theses/{r["id"]}.md"><img src="{r["chart"]}" width="32%" alt="{r["id"]}"></a>'
                    for r in rows if r.get("chart"))
    zones = "".join(f'\n<a href="theses/{r["id"]}.md"><img src="{r["zones_chart"]}" width="64%" alt="{r["id"]} zones"></a>'
                    for r in rows if r.get("zones_chart"))
    imgs += zones
    L.append(f"<p>{imgs}</p>\n")
    L.append(f"<sub>마지막 갱신: {rows[0]['last']} 종가 · 데이터: KRX 일별 종가</sub>\n")
    return L


def build():
    items = sorted(load(), key=sort_key, reverse=True)
    latest = items[0] if items else None
    pages = render_preview(ROOT / latest["file"]) if latest else []

    L = []
    L.append("# MIFFY 7시 리포트\n")
    L.append("> 매일 아침 07:00 (일요일 제외) · 06:00 미국장 마감 이후 이슈 반영\n")
    L.append("**English** — A daily Korean-language market brief from QUANTIFI (Sogang University quant society), published at 07:00 KST Monday–Saturday after the U.S. close. It covers U.S. equities, macro, the Korean equity outlook and FX/commodities/bonds. Index forecasts from society discussions are added before key data releases, and quant notes appear occasionally.\n")
    L.append("**페이지 구성**\n")
    L.append("| 페이지 | 내용 |")
    L.append("|---|---|")
    for pg, desc in PAGE_GUIDE:
        L.append(f"| {pg} | {desc} |")
    L.append("")
    L.append("**+α** : 주요 지표 발표 전날 학회원 토론 기반 지수 예측치 · 퀀트 분석(비정기)\n")

    if latest:
        L.append("## 최신 리포트\n")
        L.append(f"### [{latest['title']}]({latest['file']})")
        if latest.get("subtitle"):
            L.append(f"*{latest['subtitle']}*  ")
        L.append(f"{kdate(latest['date'])} · {TYPES.get(latest['type'], latest['type'])}\n")
        imgs = "".join(
            f'<a href="{latest["file"]}"><img src="previews/{n}" width="32%" alt="p.{i + 1}"></a> '
            for i, n in enumerate(pages)
        )
        L.append(f"<p>{imgs.strip()}</p>\n")

    L.extend(thesis_section())

    L.append("## 리포트 목록\n")
    L.append("| 날짜 | 구분 | 제목 |")
    L.append("|---|---|---|")
    for r in items:
        L.append(f"| {kdate(r['date'])} | {TYPES.get(r['type'], r['type'])} | [{r['title']}]({r['file']}) |")
    L.append("")

    README.write_text("\n".join(L), encoding="utf-8")
    print(f"README.md 갱신 완료 ({len(items)}건)")


def add(a):
    src = Path(a.pdf)
    dest = Path("reports") / f"{a.date}_{a.type}{src.suffix}"
    (ROOT / "reports").mkdir(exist_ok=True)
    shutil.copy(src, ROOT / dest)
    items = [r for r in load() if r["file"] != str(dest)]
    items.append({"date": a.date, "type": a.type, "title": a.title,
                  "subtitle": a.subtitle or "", "file": str(dest)})
    save(sorted(items, key=sort_key, reverse=True))
    print(f"추가: {dest}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("add")
    s.add_argument("pdf")
    s.add_argument("--date", required=True)
    s.add_argument("--type", choices=list(TYPES), default="daily")
    s.add_argument("--title", required=True)
    s.add_argument("--subtitle")
    a = p.parse_args()
    if a.cmd == "add":
        add(a)
    build()

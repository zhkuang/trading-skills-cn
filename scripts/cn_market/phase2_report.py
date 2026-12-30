"""Retrospective outputs. These files are never read by the selection step."""

import json

from .assessment import fmt


def text_report(frames, report, results, pick):
    lines = [
        "# 第二阶段 · 事后对照",
        "",
        "所有情景均为历史模拟。行业延续看触发后 5 个交易日收盘，交易遵循次日开盘假设。交易窗口尾部不延长，不把未知记成失败。",
        "",
        "## 换期全行业扫描",
        "",
        f"共 {len(frames)} 天，{len(report['rows'])} 个行业日。无信号日 {len(report['no_signal'])} 天。",
    ]
    if pick:
        row = pick["ranking"][0]
        lines.append(
            f"按预先登记选中 {pick['day']} 的{row['name']}。当日共有 {pick['count']} 个行业满足。"
        )
    lines += ["", "| 观察状态 | 合计 | 5 日后延续 | 未延续 | 未知 |", "|---|---:|---:|---:|---:|"]
    for state, label in (
        ("initial", "期初满足"),
        ("start", "新触发"),
        ("repeat", "连续满足"),
        ("absent", "未满足"),
    ):
        t = report["totals"][state]
        lines.append(
            f"| {label} | {t['total']} | {t['continued']} | {t['failed']} | {t['unknown']} |"
        )
    lines += [
        "",
        "未满足行中随后延续的数量，表示向前看 5 日涨且跑赢宽基的窗口。重复窗口、同一市场中的多个行业高度相关，不能作为独立交易。",
    ]
    m = report["matched"]
    if m["days"]:
        lines.append(
            f"事后补查同日两组均有样本、且已知后续结果的 {m['days']} 天。每日等权，新触发组随后延续比例均值 {fmt(m['start_pct'])}%，未触发组 {fmt(m['absent_pct'])}%。其中 {m['start_better']} 天新触发组的比例更高。"
        )
    for key, x in results.items():
        control = x["control"]
        lines += [
            "",
            f"## {x['name']} · {x['instrument']}",
            "",
            f"{x['days']} 个判断日。"
            + (
                f"按 {control['period'][0]} 至 {control['period'][1]} 匹配到{control['name']}。"
                if control
                else "对照不足。"
            ),
            f"[含未成交的模拟记录]({key}/replay.json) · [首日判断]({key}/days/{x['observations'][0]['day']}/review.md)",
            "",
        ]
        check = x["after_market_signal"]
        if check:
            lines.append(
                f"首次市场条件出现后 5 个交易日（{check['from']} 至 {check['through']}），收盘到收盘。"
            )
            comparisons = {
                "行业": check["industry"],
                "产品": check["product"],
                "走势相近行业": check["matched"],
                **check["benchmarks"],
                **check["peers"],
            }
            lines.append("　".join(f"{label} {fmt(val)}%" for label, val in comparisons.items()))
            lines.append("")
        if x["exposure"]:
            fund = x["exposure"]
            lines += [
                f"[持仓依据]({fund['url']})　{fund['note']} 同期接口可见前三大占净资产 {fmt(fund['top3_pct'])}%。",
                "",
            ]
        lines += [
            "| 入口 | 首次满足 | 行业随后 5 日 | 超额百分点 | 买入 | 卖出 | 持仓净收益% | 对宽基百分点 | 持仓回撤% | 退出距峰值% | 状态 |",
            "|---|---|---:|---:|---|---|---:|---:|---:|---:|---|",
        ]

        def fill(v):
            return f"{v['day']} @ {v['price']}" if v else "—"

        for title, t in zip(("信息", "市场", "同时"), x["entries"], strict=True):
            f = t.get("forward", {})
            values = [
                title,
                t["entry_trigger"] or "无",
                fmt(f.get("return_pct")),
                fmt(f.get("excess_pp")),
                fill(t["entry"]),
                fill(t["exit"]),
                fmt(t["net_pct"]),
                fmt(t["excess_pp"]),
                fmt(t["drawdown_pct"]),
                fmt(t["giveback_pct"]),
                t["status"],
            ]
            lines.append("| " + " | ".join(values) + " |")
        lines += [
            "",
            (
                "固定同时满足的起点。"
                if x["exit_origin"] == "both"
                else "无预设信息锚，以下固定市场入口，属于入选后补充分析。"
            )
            + "退出后的收盘范围从模拟退出日算到到期组卖出前一天。",
            "",
            "| 退出条件 | 触发 | 卖出 | 损益元 | 账户回撤% | 后续收盘相对卖价 | 状态 |",
            "|---|---|---|---:|---:|---|---|",
        ]
        for title, t in zip(("逻辑或到期", "加入行情", "再加价格"), x["exits"], strict=True):
            trigger = t["exit_trigger"]
            bounds = t["post_exit_range"]
            values = [
                title,
                trigger["day"] + " " + "、".join(trigger["reasons"]) if trigger else "—",
                fill(t["exit"]),
                fmt(t["pnl_cny"]),
                fmt(t["max_drawdown_pct"]),
                " 至 ".join(fmt(z) + "%" for z in bounds) if bounds else "—",
                t["status"],
            ]
            lines.append("| " + " | ".join(values) + " |")
    lines += [
        "",
        "10 万元、1000 份、单边 10 基点。持仓口径按实际投入，账户口径包含闲置现金。日线无法验证真实成交。时间窗口重叠，三个入口可能得到同一笔结果。未预登记信息锚的案例只做市场路径，其他入口不作评价。",
    ]
    return "\n".join(lines) + "\n"


def render(out, frames, report, results, pick):
    (out / "review.md").write_text(text_report(frames, report, results, pick), encoding="utf8")
    payload = {
        "frames": frames,
        "totals": report["totals"],
        "picked": pick and pick["day"],
        "cases": {
            k: {
                "name": v["name"],
                "sector": v["sector"],
                "instrument": v["instrument"],
                "observations": v["observations"],
                "entries": v["entries"],
            }
            for k, v in results.items()
        },
    }
    (out / "index.html").write_text(
        PAGE.replace(
            "/*DATA*/",
            json.dumps(payload, allow_nan=False, ensure_ascii=False).replace("<", "\\u003c"),
        ),
        encoding="utf8",
    )


PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>全行业观察 · 第二阶段</title>
<style>
*{box-sizing:border-box}body{font:15px/1.65 system-ui,"Microsoft YaHei",sans-serif;background:#f5f5ef;color:#173441;margin:0}
main{max-width:1140px;padding:30px 19px 60px;margin:auto}h1,h2,h3,p{margin:0 0 8px}h1{font-size:clamp(26px,4vw,38px);letter-spacing:-.04em}
h2{font-size:20px}h3{font-size:16px}.muted,small{color:#53696d;font-size:13px}a{color:#076a62}
section{background:#fff;margin:18px 0;border:1px solid #dfe4db;padding:22px;border-radius:14px}
header,nav{display:flex;justify-content:space-between;flex-wrap:wrap;align-items:center;gap:10px}
button,select{background:white;color:#154c50;border:1px solid #bdd1cf;font:inherit;border-radius:8px;padding:5px 12px;cursor:pointer}
button:hover,button:focus-visible{background:#e7f4ee}input{width:100%;accent-color:#0a756a;margin:12px 0}
#rank{display:grid;grid-template-columns:repeat(3,1fr);gap:6px 12px;margin:15px 0}
.item{padding:6px 8px;border-radius:6px;background:#f3f5f4;display:grid;grid-template-columns:27px 1fr auto;align-items:center;gap:4px}
.item b{font-size:14px}.yes{background:#def2ea;color:#075549}.item span{text-align:right;font-variant-numeric:tabular-nums}.item small{font-size:12px}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:10px;margin:12px 0}.stats div{padding:14px;background:#f2f6f4;border-radius:9px}
strong{display:block;font-size:21px}table{width:100%;border-collapse:collapse;white-space:nowrap}th,td{text-align:left;padding:8px 15px 8px 0;border-bottom:1px solid #e3e8e5;font-variant-numeric:tabular-nums}.scroll{overflow:auto;margin-bottom:8px}
@media(max-width:800px){#rank,.stats{grid-template-columns:repeat(2,1fr)}section{padding:14px}main{padding:14px 10px}.item{font-size:13px;grid-template-columns:19px 1fr auto;gap:2px}.item b{font-size:12px}}@media(max-width:475px){#rank{grid-template-columns:1fr}.stats div{padding:9px}strong{font-size:17px}}
</style>
<main>
<header><div><small>沪深市场　/　跨案例研究　/　第二阶段</small><h1>行业走强以后，能持续吗？</h1></div><a href="review.md">查看模拟与退出明细 ↗</a></header>
<p class="muted">事后复核 · 2025 年 2—3 月全行业扫描 · 仅作研究，不含交易指令</p>
<section><nav><h2 id="day"></h2><button id="first">回到首次入选日</button></nav>
<div class="stats" id="stats"></div>
<input aria-label="切换交易日" type="range" id="slider" min="0" value="0">
<nav><span class="muted">按近 5 日涨跌幅排序。浅绿色表示上涨且跑赢沪深 300。</span><a id="raw">当日快照 ↗</a></nav>
<div id="rank"></div></section>
<section><h2>5 个交易日后再检查</h2><p>要求行业继续上涨且跑赢沪深 300。末尾观察不足的记录保留为未知。</p>
<div class="scroll"><table><thead><tr><th>此前状态</th><th>窗口数</th><th>延续</th><th>未延续</th><th>未知</th></tr></thead><tbody id="counts"></tbody></table></div>
<small>未满足却随后延续的行情，用于复核漏掉的机会。同一行情可能覆盖多个窗口，不能当成独立样本。</small></section>
<section><nav><h2>哪个环节改变了结果？</h2><select aria-label="选择案例" id="case"></select></nav>
<p id="description"></p><div class="scroll"><table><thead><tr><th>观察条件</th><th>首次满足</th><th>模拟买入</th><th>模拟卖出</th><th>持仓净收益</th><th>持仓回撤</th><th>结果</th></tr></thead><tbody id="trades"></tbody></table></div>
<a id="casefile">打开首日判断 ↗</a><p class="muted">相同触发的行只对应一条路径。单边成本 10 基点，次日开盘推算。未预设信息锚的案例只评价市场路径。旅游产品只作范围错配对照。</p></section>
</main>
<script>
const data=/*DATA*/, el=id=>document.getElementById(id),slider=el('slider'),sel=el('case');
function add(parent,tag,txt,cls){let a=document.createElement(tag);if(cls)a.className=cls;if(txt!=null)a.textContent=txt;parent.append(a);return a}
function row(id,items){let tr=add(el(id),'tr');for(let v of items)add(tr,'td',v)}
function pct(n){return n==null?'—':(n>0?'+':'')+n.toFixed(2)+'%'}
const day=d=>d?d.slice(0,4)+' / '+d.slice(4,6)+' / '+d.slice(6):'—';
function draw(){
 let f=data.frames[Number(slider.value)];el('day').textContent=day(f.day)+' 收盘';
 el('raw').href='scan/'+f.day+'/snapshot.json';
 el('stats').replaceChildren();el('rank').replaceChildren();
 for(const [name,v] of [['当日上涨行业',f.up+' / 31'],['满足观察条件',f.count+' / 31'],['沪深 300 近 5 日',pct(f.benchmarks['000300.SH'])],['当日最强候选',f.count?f.ranking[0].name:'无']]){
 let box=add(el('stats'),'div');add(box,'small',name);add(box,'strong',v)}
 for(const r of f.ranking){
 let box=add(el('rank'),'div',null,r.met?'item yes':'item');add(box,'small',r.rank);add(box,'b',r.name);add(box,'span',pct(r.return_5d))}
}
slider.max=data.frames.length-1;slider.oninput=draw;
el('first').onclick=()=>{slider.value=Math.max(0,data.frames.findIndex(f=>f.day===data.picked));draw()};el('first').click();
for(let [k,title] of Object.entries({initial:'期初满足',start:'新触发',repeat:'连续满足',absent:'当日未满足'})){
 let t=data.totals[k];row('counts',[title,t.total,t.continued,t.failed,t.unknown])}
for(let [k,c] of Object.entries(data.cases))add(sel,'option',c.name).value=k;
sel.onchange=()=>{
 let c=data.cases[sel.value];el('trades').replaceChildren();el('description').textContent=c.sector+'　·　'+c.instrument+'　·　'+c.observations.length+' 个观察日';
 el('casefile').href=sel.value+'/days/'+c.observations[0].day+'/review.md';
 c.entries.forEach((e,i)=>row('trades',[['信息','市场','同时满足'][i],day(e.entry_trigger),day(e.entry?.day),day(e.exit?.day),pct(e.net_pct),pct(e.drawdown_pct),e.status]))
};sel.onchange();
</script></html>"""

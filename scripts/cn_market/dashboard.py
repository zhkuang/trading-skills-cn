"""Local retrospective view. Never pass this whole-period file to a historical decision."""

import html
import json


def render(snapshots, scenarios):
    rows = []
    for s in snapshots:
        d = s["day"]
        rows.append(
            {
                "date": d,
                "closes": [
                    s["series"][k].get(d, {}).get("close") for k in ("sector", "market", "product")
                ],
                "rel": s["excess_pp"],
                "flag": s["market_candidate"],
                "events": s["information"],
            }
        )
        if "structure" in s:
            v = s["structure"]
            b = v["stock_breadth"]
            m = v["industry_breadth"]
            rows[-1].update(
                adv=b["up"],
                n=b["observed"],
                total=b["roster"],
                market=m["up"],
                industryN=m["n"],
                share=v["industry_share"],
                rank=v["rank_5d"],
                outside=v["outside_top"],
                fund=v["fund"],
                sensitivity=v["sensitivity"],
                thesis=s["thesis"],
                peers=v["excess_5d"],
            )
    b = next((s["breadth"] for s in snapshots if s["breadth"]), None)
    context = "7 月 25 日分股数据不完整，未计算行业广度。"
    if b:
        r = b["sector"]
        context = f"7 月 25 日有涨跌幅的 {r['observed']} 只行业样本中，{r['up']} 只上涨。"
        if b["basket"]:
            context += f"申赎篮子中的 {len(b['basket'])} 只证券有 {b['overlap']} 只与行业重合。交集不代表权重。"

    def trade(t):
        return f"{t['day'][4:6]} / {t['day'][6:]} · {t['price']:.3f}" if t else "—"

    lines = []
    for name, r in zip(["到期对照", "加入行情退出", "再加风险上限"], scenarios, strict=True):
        trigger = r["exit_trigger"]
        reason = "、".join(trigger["reasons"]) + " " + trigger["day"] if trigger else "—"
        pnl = f"{r['pnl_cny']:+.2f}" if r["pnl_cny"] is not None else "未知"
        lines.append(
            "<tr>"
            + "".join(
                "<td>" + html.escape(t) + "</td>"
                for t in [name, trade(r["entry"]), reason, trade(r["exit"]), pnl, r["status"]]
            )
            + "</tr>"
        )
    payload = json.dumps(rows, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    return (
        TEMPLATE.replace("/*DATA*/", payload)
        .replace("<!--TABLE-->", "".join(lines))
        .replace(
            "<!--SCOPE-->",
            "逐日市场广度按申万一级行业统计，家电广度按当期沪深成员统计。7 月 25 日另有全市场个股校验。"
            if "structure" in snapshots[0]
            else "仅 7 月 25 日有分股核验。",
        )
        .replace("<!--NOTE-->", html.escape(context))
    )


TEMPLATE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>家电以旧换新 · 2024 年研究回放</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f5f1;color:#162f37;font:15px/1.7 system-ui,"Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1090px;margin:auto;padding:32px 20px 60px}header,.row{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
small,.sub{color:#52676e;font-size:13px}small{letter-spacing:.08em}h1,h2,p{margin:0}h1{font-size:clamp(25px,4vw,36px);letter-spacing:-.04em}h2{font-size:19px}
section{background:white;border:1px solid #dde3dc;border-radius:14px;padding:20px 24px;margin-top:18px}
nav{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}button{border:1px solid #c7d6d3;border-radius:7px;background:#fff;color:#164f50;padding:7px 11px;cursor:pointer}button:hover,button:focus-visible{background:#e7f4ee}
#legend{display:flex;gap:20px;flex-wrap:wrap;font-weight:600}svg,input{width:100%;display:block}svg{touch-action:pan-y}input{accent-color:#16766b;margin:4px 0 14px}#day{font-weight:650;font-size:20px}
aside{padding:14px 16px;background:#eef5f2;border-radius:10px}a{color:#146659}ul{padding-left:19px;margin:5px 0}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px}th,td{text-align:left;border-bottom:1px solid #e3e9e6;padding:10px 13px 10px 0}th{color:#617379;font-weight:500}.scroll{overflow:auto;margin:8px 0 14px}footer{margin-top:15px}
@media(max-width:620px){main{padding:18px 10px}section{padding:14px}#legend{gap:8px;font-size:13px}nav{gap:4px}button{padding:6px 8px}}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:10px;margin:10px 0}
.stats div{background:#f4f7f6;padding:11px;border-radius:9px}.stats strong{display:block;font-size:19px}
#details{padding:12px 0}#structure{margin-top:12px;border-top:1px solid #e3e9e6}#scope{margin:7px 0}
</style>
<main><header><div><small>沪深市场　 /　 历史研究　 /　 2024.07 — 09</small><h1>家电以旧换新</h1></div><span>事后回放 · 不含真实交易</span></header>
<section><div class="row"><h2>行业、宽基与 ETF 走在一起吗？</h2><span class="sub">7 月 25 日收盘归一为 100 · 未复权价格</span></div>
<nav><button data-day="20240725">7 月 25 日　政策加力</button><button data-day="20240731">7 月 31 日　月末</button><button data-day="20240826">8 月 26 日　执行细化</button><button data-day="20240930">9 月 30 日　期末</button></nav>
<div id="legend"></div><svg role="img" aria-label="价格对照折线图，使用下方滑块选择观察日" id="chart"></svg>
<input type="range" id="cursor" min="0" value="0" aria-label="交易日">
<div class="row"><span id="day"></span><span id="signal"></span><a id="review">查看当天判断页 ↗</a></div>
<div id="structure" hidden><div class="stats" id="metrics"></div>
<div class="row"><b>上涨覆盖率</b><span class="sub">深绿为家电股，灰蓝为全市场一级行业 · 虚线为 50%</span></div>
<svg id="breadth" aria-label="家电股与申万一级行业上涨覆盖率"></svg>
<p id="scope" class="sub"></p><p id="exposure"></p><p id="details"></p></div>
<aside><strong>截至所选日期可纳入的政策材料</strong><ul id="events"></ul><p class="sub">文件只有日期时，按下一交易日纳入。记录不代表系统在历史当天收到过消息。</p></aside></section>
<section><h2>三种退出条件的差异</h2><div class="scroll"><table><thead><tr><th>模拟情景</th><th>买入日与价格</th><th>退出触发</th><th>卖出日与价格</th><th>损益 / 元</th><th>结果</th></tr></thead><tbody><!--TABLE--></tbody></table></div>
<p class="sub">已知案例，单次假设持有 1000 份，单边成本 10 基点。下一交易日开盘估算，实际成交未知。样本中未见撤销补贴事件，第一组以 20 日到期退出。<a href="review.md">完整假设与回撤</a></p></section>
<footer class="sub"><!--NOTE--> <!--SCOPE--> 全期图表仅供事后复核。</footer></main>
<script>
const data=/*DATA*/, $=id=>document.getElementById(id), cur=$('cursor'), chart=$('chart');
cur.max=data.length-1;
const base=data.findIndex(r=>r.date==='20240725');cur.value=base;
const colors=['#007567','#566ba0','#be681a'],names=['申万家电','沪深 300','家电 ETF'],values=data.map(r=>r.closes.map((v,i)=>v>0&&data[base].closes[i]>0?v/data[base].closes[i]*100:null));
const valid=values.flat().filter(x=>x!==null),lo=Math.floor(Math.min(...valid,99)/5)*5,hi=Math.ceil(Math.max(...valid,101)/5)*5;
const date=d=>d.slice(4,6)+'/'+d.slice(6);
function draw(){
 const i=Number(cur.value),r=data[i],w=chart.clientWidth,h=w<500?220:290,x=j=>36+(w-60)*j/(data.length-1),y=v=>12+(hi-v)/(hi-lo)*(h-42);
 chart.setAttribute('viewBox',[0,0,w,h].join(' '));
 let svg='';
 for(let n=lo;n<=hi;n+=5)svg+='<path stroke="'+(n===100?'#adbbb7':'#e3eae7')+'" d="M36 '+y(n)+' H'+(w-24)+'"/><text font-size="11" fill="#50676d" x="2" y="'+(y(n)+4)+'">'+n+'</text>';
 data.forEach((row,j)=>{if(j% (w<500?12:8)===0||j===data.length-1)svg+='<text font-size="11" text-anchor="middle" fill="#516870" x="'+x(j)+'" y="'+(h-6)+'">'+date(row.date)+'</text>'});
 svg+='<path stroke="#526e76" stroke-dasharray="4 3" d="M'+x(i)+' 6 V'+(h-23)+'"/>';
 $('legend').replaceChildren();
 colors.forEach((c,k)=>{let line='',move=true;values.forEach((row,j)=>{if(row[k]===null){move=true;return}line+=(move?'M':'L')+x(j)+' '+y(row[k])+' ';move=false});
 svg+='<path d="'+line+'" stroke="'+c+'" fill="none" stroke-width="2.3"/>';
 let v=values[i][k];if(v!==null)svg+='<circle cx="'+x(i)+'" cy="'+y(v)+'" r="4" stroke="white" fill="'+c+'"/>';
 let label=document.createElement('span');label.style.color=c;label.textContent=names[k]+' '+(v===null?'—':v.toFixed(2));$('legend').append(label)});
 chart.innerHTML=svg;
 $('day').textContent='2024 / '+date(r.date);$('signal').textContent=r.rel===null?'缺少可比价格':'行业 5 日超额 '+r.rel.toFixed(2)+' 个百分点 · '+(r.flag?'满足观察条件':'未满足观察条件');
 $('review').href='days/'+r.date+'/review.md';$('events').replaceChildren();
 if(r.peers){
  $('structure').hidden=false;$('metrics').replaceChildren();
  for(const [title,value] of [['上涨行业',r.market+' / '+r.industryN],['上涨家电股',r.adv+' / '+r.n],['家电成交占比',r.share==null?'待核':r.share.toFixed(2)+'%'],['家电 5 日排名',r.rank==null?'待核':r.rank+' / 31'],['剔除前三大后上涨',r.outside?r.outside.up+' / '+r.outside.observed:'尚无季报']]){
    const card=document.createElement('div'),v=document.createElement('strong');v.textContent=value;card.append(title,v);$('metrics').append(card)
  }
  const g=$('breadth');g.setAttribute('viewBox','0 0 '+w+' 113');
  let fig='<path stroke="#a2afaf" stroke-dasharray="3 3" d="M36 55 H'+(w-24)+'"/><text font-size="10" x="2" y="58">50%</text>';
  for(let j of [1,0]){
   let line='',start=true;data.forEach((z,k)=>{let n=j?z.industryN:z.n;if(!n){start=true;return}let p=100*(j?z.market:z.adv)/n;
    line+=(start?'M':'L')+x(k)+' '+(105-p)+' ';start=false;});
   fig+='<path stroke="'+colors[j]+'" stroke-width="'+(j?1.3:2)+'" fill="none" d="'+line+'"/>';
  }
  g.innerHTML=fig+'<path stroke="#354d52" d="M'+x(i)+' 0 V110"/>';
  $('scope').textContent='近 5 日超额（百分点）　'+Object.entries(r.peers).map(([k,v])=>k+' '+(v==null?'—':v.toFixed(2))).join('　')+(r.sensitivity?'。若退出日不计，家电上涨 '+r.sensitivity.up+'/'+r.sensitivity.observed+'。':'')+(r.n<r.total?'  有报价 '+r.n+' / '+r.total+'。':'');
  const weight=v=>v==null?'未知':v.toFixed(2)+'%';
  $('exposure').textContent=r.fund?'6 月末持仓，按 '+date(r.fund.published)+' 披露版核算。已披露占净资产 '+weight(r.fund.covered_pct)+'，前三大 '+weight(r.fund.top_pct)+'，六家整机相关公司 '+weight(r.fund.related_pct)+'。':'尚未纳入本期季报，不用后续持仓估算。';
  $('details').textContent=r.thesis+'。'
 }
 for(const e of r.events){let a=document.createElement('a'),li=document.createElement('li');a.href=e.url;a.textContent=e.published;li.append(a,'　',e.summary);$('events').append(li)}
}
cur.oninput=draw;window.onresize=draw;
document.querySelectorAll('button').forEach(b=>b.onclick=()=>{cur.value=data.findIndex(r=>r.date===b.dataset.day);draw()});
chart.onclick=e=>{cur.value=Math.round((e.clientX-chart.getBoundingClientRect().left-36)/(chart.clientWidth-60)*Number(cur.max));draw()};draw()
$('breadth').onclick=chart.onclick;
</script></html>"""

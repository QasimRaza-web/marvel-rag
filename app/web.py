"""MOBIUS: custom web page. Run:  python app/web.py"""
import re

from fastapi import Request
from fastapi.responses import HTMLResponse
from gradio import Server
from pydantic import BaseModel

# reuse the limits, cache and settings from app.py
from app import (AIError, CACHE_SIZE, MAX_QUESTION, answer, cited_passages,
                 known_names, over_limit)

server = Server()
cache = {}


class Question(BaseModel):
    text: str


@server.post("/ask")
def ask(q: Question, request: Request):
    text = q.text.strip()
    fail = lambda message: {"answer": message, "sources": []}
    if not text or len(text) > MAX_QUESTION:
        return fail(f"Please ask a question under {MAX_QUESTION} characters.")
    key = " ".join(text.lower().split())
    if key in cache:
        return cache[key]
    problem = over_limit(request.client.host)
    if problem:
        return fail(problem)
    try:
        reply, passages = answer(text)
    except AIError as error:
        return fail(str(error))
    except Exception as error:
        print(f"Error: {type(error).__name__}: {error}")
        return fail("Something went wrong. Please try again.")
    sources = {p["url"]: p["title"] for _, p in cited_passages(reply, passages)}
    clean = re.sub(r"\s*\[\d+(?:\s*,\s*\d+)*\]", "", reply).replace("**", "")
    result = {"answer": clean,
              "sources": [{"url": u, "title": t} for u, t in sources.items()]}
    if len(cache) >= CACHE_SIZE:
        cache.pop(next(iter(cache)))
    cache[key] = result
    return result


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>MOBIUS</title>
<link href="https://fonts.googleapis.com/css2?family=Saira+Condensed:wght@700&family=Inter:wght@400;600&display=swap" rel="stylesheet">
<style>
*{box-sizing:border-box}
body{margin:0;min-height:100vh;background:#ED1D24;font:15px/1.55 Inter,system-ui,sans-serif;color:#000}
main{max-width:760px;margin:auto;padding:18px 12px;text-align:center}
h1{margin:0;font:700 64px/1 "Agency FB","Saira Condensed",sans-serif;letter-spacing:6px}
.sub{margin:4px 0 16px;font-size:12.5px;opacity:.65}
#wrap{position:relative;height:57vh}
#wrap:before{content:"";position:absolute;inset:0 20px;background:#fff;border-radius:24px;box-shadow:0 14px 40px #0004}
#chat{position:absolute;inset:40px 0 14px 20px;overflow-y:auto;padding:0 38px 0 18px;text-align:left}
#chat::-webkit-scrollbar{width:6px}
#chat::-webkit-scrollbar-thumb{background:#ffffffb3;border-radius:9px}
.q,.a{width:fit-content;max-width:85%;padding:10px 15px;border-radius:18px;margin:10px 0 4px;white-space:pre-wrap;overflow-wrap:anywhere}
.q{margin-left:auto;background:#ffe9ea;border-bottom-right-radius:5px}
.a{background:#f4f4f5;border-bottom-left-radius:5px}
.bar{display:flex;gap:4px;align-items:center;flex-wrap:wrap}
button,.src{background:none;border:0;cursor:pointer;color:#000;opacity:.5;padding:5px;display:inline-flex}
button:hover,.src:hover{opacity:1}
.src{border:1px solid #0004;border-radius:50%;margin-left:4px}
svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
#clear{position:absolute;top:10px;right:34px}
#down{position:absolute;left:calc(50% - 18px);bottom:12px;width:36px;height:36px;justify-content:center;align-items:center;background:#fff;border-radius:50%;box-shadow:0 3px 12px #0005;opacity:1}
#down[hidden]{display:none}
#ex{display:flex;flex-direction:column;align-items:flex-start;gap:8px}
#ex[hidden]{display:none}
#ex button{border:1px solid #0003;border-radius:20px;padding:7px 12px;font:13px Inter,sans-serif;opacity:.8}
#entry{display:flex;align-items:flex-end;max-width:560px;margin:14px auto;background:#fff;border-radius:24px;padding:8px 10px 8px 18px;box-shadow:0 8px 24px #0003}
textarea{flex:1;border:0;outline:0;resize:none;font:inherit;color:#000;padding:4px 0;max-height:160px}
footer{max-width:600px;margin:auto;font-size:11px;opacity:.7}
footer a{color:#000}
</style></head><body><main>
<h1>MOBIUS</h1>
<p class="sub">Ask about Marvel characters, teams, places and stories. Each question is answered on its own.</p>
<div id="wrap"><div id="chat"><div id="ex"></div></div>
<button id="clear" title="Clear chat"></button>
<button id="down" title="Go to latest" hidden></button></div>
<div id="entry"><textarea id="box" rows="1" maxlength="300" placeholder="Ask MOBIUS..." aria-label="Question"></textarea><button id="send" title="Send"></button></div>
<footer>Text from the <a href="https://marvel.fandom.com" target="_blank">Marvel Database</a>, licensed <a href="https://www.fandom.com/licensing" target="_blank">CC BY-SA</a>, dump of 27 November 2026. An unofficial fan project, not affiliated with Marvel. AI answers can be wrong, so check the sources. Questions are not saved by this app; they are sent to Groq to write the answer. Please don't enter personal information.</footer>
</main><script>
const $=id=>document.getElementById(id), chat=$("chat"), box=$("box");
const icon=d=>`<svg viewBox="0 0 24 24"><path d="${d}"/></svg>`;
const I={copy:"M9 9h11v11H9zM5 15H4V4h11v1",share:"M12 15V3m-5 5 5-5 5 5M5 13v8h14v-8",retry:"M20 11a8 8 0 1 0-2 6m2-12v6h-6",link:"M10 14a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-1 1m2 4a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l1-1"};
$("send").innerHTML=icon("M12 20V4m-7 7 7-7 7 7");
$("down").innerHTML=icon("M12 4v16m-7-7 7 7 7-7");
$("clear").innerHTML=icon("M4 7h16M10 3h4M6 7l1 14h10l1-14");
let busy=false;
const bottom=()=>chat.scrollTop=chat.scrollHeight;
const arrow=()=>$("down").hidden=chat.scrollHeight-chat.scrollTop-chat.clientHeight<60;
chat.onscroll=arrow;
$("down").onclick=()=>chat.scrollTo({top:chat.scrollHeight,behavior:"smooth"});
function add(cls,text){const d=document.createElement("div");d.className=cls;d.textContent=text;chat.append(d);return d}
function button(bar,name,title,run){const b=document.createElement("button");b.title=title;b.innerHTML=icon(I[name]);b.onclick=run;bar.append(b)}
async function send(text){
  text=text.trim(); if(!text||busy)return; busy=true;
  $("ex").hidden=true; box.value=""; box.style.height="auto";
  add("q",text); const a=add("a","Searching the wiki..."); bottom();
  let r;
  try{r=await(await fetch("ask",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({text})})).json()}
  catch{r={answer:"Could not reach the server.",sources:[]}}
  a.textContent=r.answer;
  const bar=add("bar","");
  button(bar,"copy","Copy",()=>navigator.clipboard.writeText(r.answer));
  button(bar,"share","Share",()=>navigator.share?navigator.share({text:r.answer}).catch(()=>{}):navigator.clipboard.writeText(r.answer));
  button(bar,"retry","Ask again",()=>send(text));
  for(const s of r.sources){const l=document.createElement("a");l.className="src";l.href=s.url;l.target="_blank";l.rel="noopener";l.title=s.title;l.innerHTML=icon(I.link);bar.append(l)}
  busy=false; bottom(); arrow();
}
for(const t of ["Who are the founding members of the Avengers?","Who is the Merc with a Mouth?","How did Gwen Stacy die?"]){const b=document.createElement("button");b.textContent=t;b.onclick=()=>send(t);$("ex").append(b)}
$("send").onclick=()=>send(box.value);
box.onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();send(box.value)}};
box.oninput=()=>{box.style.height="auto";box.style.height=box.scrollHeight+"px"};
$("clear").onclick=()=>{if(busy)return;chat.querySelectorAll(".q,.a,.bar").forEach(e=>e.remove());$("ex").hidden=false;arrow()};
</script></body></html>"""


@server.get("/", response_class=HTMLResponse)
def home():
    return PAGE


if __name__ == "__main__":
    print("Getting ready (this takes a little while)...")
    known_names()
    server.launch()

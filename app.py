# app.py — Prototype S (Groq + Docs + Memory + Timeframe + Inline Voice I/O — Ultra Dark Mode)
import os, re, datetime, requests, subprocess, sys
import streamlit as st
import streamlit.components.v1 as components

# ---------- Retrieval + Memory ----------
try:
    from retrieval import Retriever
except ModuleNotFoundError:
    from retrivel import Retriever  # fallback if older filename exists
from memory_store import MemoryStore

# ---------- PAGE CONFIG ----------
st.set_page_config(page_title="Prototype S", page_icon="🧠", layout="wide")

# ---------- STYLE ----------
st.markdown("""
<style>
/* GLOBAL THEME */
:root {
  color-scheme: dark;
}
html, body, [data-testid="stAppViewContainer"] {
  background-color: #000000 !important;
  color: #ffffff !important;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
}

/* HEADER */
.ps-header {
  text-align:center;
  color:#ffffff;
  margin-bottom:6px;
}
.ps-sub {
  color:#a0a0a0;
  text-align:center;
  margin-bottom:15px;
  font-size:14px;
}

/* CHAT BUBBLES */
.stChatMessage[data-testid="stChatMessage"][class*="user"] {
  background: #007aff;
  color: #fff;
  border-radius: 18px 18px 4px 18px;
  padding: 10px 14px;
  margin: 6px 0;
  width: fit-content;
  border: none;
}
.stChatMessage[data-testid="stChatMessage"][class*="assistant"] {
  background: #1a1a1a;
  color: #ffffff;
  border-radius: 18px 18px 18px 4px;
  padding: 10px 14px;
  margin: 6px 0;
  width: fit-content;
  border: 1px solid #2a2a2a;
}

/* CHAT INPUT */
[data-testid="stChatInput"] textarea {
  background-color: #111111 !important;
  border: 1px solid #2a2a2a !important;
  color: #ffffff !important;
  border-radius: 24px !important;
  padding: 12px 50px 12px 14px !important;
  font-size: 15px;
}
[data-testid="stChatInputSubmitButton"] button {
  background-color: #007aff !important;
  color: #fff !important;
  border: none !important;
  border-radius: 18px !important;
}

/* MIC BUTTON INSIDE INPUT */
.cc-mic {
  position: absolute;
  right: 56px;
  bottom: 10px;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  border: 1px solid #3a3a3a;
  background: #000000;
  color: #ffffff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 1px 3px rgba(255,255,255,0.08);
}
.cc-mic[aria-pressed="true"] {
  background: #1f1f1f;
  border-color: #007aff;
  color: #007aff;
}

/* SIDEBAR DARK MODE */
[data-testid="stSidebar"] {
  background: #000000 !important;
  border-right: 1px solid #1a1a1a;
  color: #ffffff !important;
}
[data-testid="stSidebar"] * {
  color: #ffffff !important;
}

/* SLIDERS + SELECTBOX */
.stSlider label, .stSelectbox label {
  color: #ffffff !important;
}

/* FOOTER */
hr { border-color: #1f1f1f !important; }
.ps-footer {
  text-align:center;
  color:#6f6f6f;
  margin-top:12px;
  font-size:13px;
}
</style>

<div class="ps-header">
  <h1 style="margin-bottom:4px;">🧠 Prototype S</h1>
  <p class="ps-sub">Groq • Docs Q&A • Hinglish Mode • Memory • Voice Input + Output</p>
</div>
<hr>
""", unsafe_allow_html=True)

# ---------- TIMEFRAME HELPERS ----------
def extract_year(t: str):
    if not t: return None
    m = re.findall(r"\b(19\d{2}|20\d{2}|2100)\b", t)
    return int(m[0]) if m else None

def resolve_timeframe(q: str):
    ql = (q or "").lower()
    y = extract_year(ql)
    if y:
        st.session_state["timeframe_year"] = y
        return y
    if any(w in ql for w in ["now", "today", "current", "abhi", "aaj"]):
        y = datetime.datetime.now().year
        st.session_state["timeframe_year"] = y
        return y
    if any(w in ql for w in ["then", "tab", "that time", "us time"]):
        return st.session_state.get("timeframe_year")
    return st.session_state.get("timeframe_year")

# ---------- SIDEBAR ----------
st.sidebar.header("⚙️ Controls")
mode = st.sidebar.selectbox("Answer Mode", ["Ask (Groq AI)", "Docs only", "Hybrid (Docs+Groq)"])
hinglish = st.sidebar.checkbox("Hinglish replies", value=True)
max_lines = st.sidebar.slider("Max lines per answer", 3, 12, 7)
model_name = st.sidebar.selectbox(
    "Groq model",
    ["llama-3.1-8b-instant", "llama-3.1-70b-versatile", "mixtral-8x7b-32768", "gemma2-9b-it"],
    index=0
)
conf_th = st.sidebar.slider("Docs confidence", 0.32, 0.85, 0.55)
enable_memory   = st.sidebar.checkbox("Enable Memory", value=True)
autosave_memory = st.sidebar.checkbox("Auto-learn each turn", value=True)
sr_lang = st.sidebar.selectbox("Mic/TTS Language", ["en-IN","hi-IN","en-US"], index=0)
auto_send_voice = st.sidebar.checkbox("Auto-send on Stop", value=True)

if "mem" not in st.session_state:
    st.session_state.mem = MemoryStore()
if "history" not in st.session_state:
    st.session_state.history = []

# ---------- MIC ----------
def mount_inline_mic(lang_code="en-IN", auto_send=True):
    html = """
    <script>
    (function(){
      const root = window.parent.document;
      function findChatInput(){
        const areas = Array.from(root.querySelectorAll('textarea'));
        return areas.find(a => (a.placeholder||'').toLowerCase().includes('type here')) || areas[areas.length-1];
      }
      function findSend(){
        const btn = root.querySelector('[data-testid="stChatInputSubmitButton"] button');
        return btn;
      }
      function paste(ta,val){
        if(!ta)return;
        ta.focus(); ta.value=val;
        ta.dispatchEvent(new Event('input',{bubbles:true}));
        ta.dispatchEvent(new Event('change',{bubbles:true}));
      }
      function mount(){
        const ta=findChatInput(); if(!ta){setTimeout(mount,200);return;}
        const holder=ta.closest('div[dir="auto"]')||ta.parentElement;
        if(!holder)return;
        if(holder.querySelector('.cc-mic'))return;
        holder.style.position='relative';
        const mic=root.createElement('button');
        mic.className='cc-mic'; mic.innerText='🎙️';
        mic.setAttribute('aria-pressed','false');
        holder.appendChild(mic);
        const SR=window.SpeechRecognition||window.webkitSpeechRecognition;
        if(!SR){mic.style.opacity=.4;mic.title='Speech not supported';return;}
        let rec=null,finalText='',isRec=false;
        function startRec(){
          rec=new SR();rec.lang='__LANG__';rec.interimResults=true;rec.continuous=true;
          finalText='';isRec=true;mic.setAttribute('aria-pressed','true');
          rec.onresult=e=>{
            let interim='';
            for(let i=e.resultIndex;i<e.results.length;i++){
              const t=e.results[i][0].transcript;
              if(e.results[i].isFinal)finalText+=t+' '; else interim+=t;
            }
            const show=(finalText+' '+interim).trim();paste(ta,show);
          };
          rec.onend=()=>{
            isRec=false;mic.setAttribute('aria-pressed','false');
            const out=(finalText||ta.value||'').trim();paste(ta,out);
            if(__AUTOSEND__){const s=findSend();if(s){s.removeAttribute('disabled');s.click();}}
          };
          try{rec.start();}catch(_){}
        }
        function stopRec(){try{rec&&rec.stop();}catch(_){}}
        mic.onclick=e=>{e.preventDefault();if(!isRec)startRec();else stopRec();};
      } mount();
    })();
    </script>
    """.replace("__LANG__", lang_code).replace("__AUTOSEND__", 'true' if auto_send else 'false')
    components.html(html, height=0)

# ---------- TTS ----------
def browser_tts(text: str, lang_code="en-IN"):
    if not isinstance(text, str) or not text.strip(): return
    safe=text[:800].replace("\\","\\\\").replace("`","\\`").replace("</","<\\/")
    components.html(f"""
    <script>
      (function(){{
        const msg=new SpeechSynthesisUtterance(`{safe}`);
        const v=window.speechSynthesis.getVoices().find(x=>x.lang.includes("en-IN")||x.lang.includes("hi-IN"));
        if(v)msg.voice=v;
        msg.lang=v?.lang||"{lang_code}";
        msg.rate=1.0;
        window.speechSynthesis.cancel();
        window.speechSynthesis.speak(msg);
      }})();
    </script>
    """, height=0)

# ---------- AI + DOCS ----------
GROQ_API_KEY=os.environ.get("GROQ_API_KEY","")

def ask_groq_with_context(user_query,recalled_notes,history):
    if not GROQ_API_KEY:
        return "⚠️ Groq API key missing. (setx GROQ_API_KEY \"gsk_...\")"
    style="Reply in friendly Hinglish." if hinglish else "Reply in clear English."
    msgs=[{"role":"system","content":style}]
    yr=st.session_state.get("timeframe_year")
    if yr: msgs.append({"role":"system","content":f"Answer for YEAR={yr}."})
    if recalled_notes:
        msgs.append({"role":"system","content":"Past notes:\\n- " + "\\n- ".join(recalled_notes[:3])})
    for r,t in history[-5:]: msgs.append({"role":r,"content":t})
    msgs.append({"role":"user","content":user_query})
    headers={"Authorization":f"Bearer {GROQ_API_KEY}","Content-Type":"application/json"}
    payload={"model":model_name,"messages":msgs,"temperature":0.7}
    try:
        r=requests.post("https://api.groq.com/openai/v1/chat/completions",headers=headers,json=payload,timeout=45)
        if r.status_code!=200:return f"Groq API error: {r.text}"
        return r.json()["choices"][0]["message"]["content"].strip()
    except Exception as e:return f"Error: {e}"

def docs_answer(q:str,topk=5):
    try:
        retr=Retriever(k=topk)
        hits=retr.query(q)
        if not hits:return None,0.0
        d=float(hits[0][2] or 1.0)
        conf=max(0,min(1,1-d))
        snippet=(hits[0][0][:250]+"…") if isinstance(hits[0][0],str) else ""
        return f"📘 From Docs:\n{snippet}",conf
    except Exception as e:
        return f"Retrieval error: {e}",0.0

# ---------- CHAT ----------
st.subheader("💬 Chat", anchor=False)
mount_inline_mic(sr_lang, auto_send_voice)

for role, text in st.session_state.history[-30:]:
    with st.chat_message("user" if role=="user" else "assistant"):
        st.markdown(text)

typed_query = st.chat_input("Type here… (Hinglish ok)")

if typed_query:
    resolve_timeframe(typed_query)
    st.session_state.history.append(("user", typed_query))
    with st.chat_message("assistant"):
        st.write("🧠 Thinking...")

    recalled=st.session_state.mem.recall(typed_query,k=3) if enable_memory else []
    if mode=="Docs only":
        ans,_=docs_answer(typed_query)
        final=ans or "😕 Docs me relevant info nahi mila."
    elif mode=="Ask (Groq AI)":
        final=ask_groq_with_context(typed_query,recalled,st.session_state.history)
    else:
        ans,conf=docs_answer(typed_query)
        if ans and conf>=conf_th:
            prompt=f"Use this context:\\n{ans}\\nQ: {typed_query}"
            final=ask_groq_with_context(prompt,recalled,st.session_state.history)
        else:
            final=ask_groq_with_context(typed_query,recalled,st.session_state.history)

    st.session_state.history.append(("assistant", final))
    browser_tts(final, lang_code=sr_lang)
    if enable_memory and autosave_memory:
        snippet=(final[:280]+'…') if len(final)>280 else final
        try: st.session_state.mem.remember(f"Q:{typed_query}\\nA:{snippet}")
        except: pass
    st.rerun()

st.markdown("<hr><div class='ps-footer'>Prototype S © 2025 • Ultra Dark UI • Groq + Voice Enabled</div>", unsafe_allow_html=True)

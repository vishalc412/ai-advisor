#!/usr/bin/env python3
"""Record a real Claude Code session with AI Advisor: what the terminal showed, with times, and marks for what happened.

    python3 demo/video/cast.py <a clone of this repository> <Claude Code config folder> <out.json> "<request>" "<reply>" ["<reply>"]

The request and the replies are yours; everything else is what Claude Code and AI Advisor really did. Permission prompts are accepted, and
question menus are answered with the first choice (tick boxes: the first box). With UNTIL_BUILT="<reply>" set, that reply
is sent, at most twice, while nothing has been built. It needs `pip install pyte`, a signed-in Claude Code, and uses your normal quota.
"""
import pty,os,sys,time,select,json,struct,fcntl,termios,signal,pyte,base64,subprocess
clone,cfg,out,request,*replies=sys.argv[1:]; W,H=112,44
pid,fd=pty.fork()
if pid==0:
    os.chdir(clone); os.environ.update(TERM='xterm-256color',COLORTERM='truecolor',CLAUDE_CONFIG_DIR=cfg,ANTHROPIC_MODEL='sonnet'); os.execvp('python3',['python3','demo/live.py',request])
fcntl.ioctl(fd,termios.TIOCSWINSZ,struct.pack('HHHH',H,W,0,0))
screen=pyte.Screen(W,H); stream=pyte.ByteStream(screen); t0=time.time(); ev=[]; marks=[]; last=time.time()
def pump(sec):
    global last
    end=time.time()+sec
    while time.time()<end:
        r,_,_=select.select([fd],[],[],0.05)
        if r:
            try: d=os.read(fd,65536)
            except OSError: return
            ev.append([round(time.time()-t0,3),base64.b64encode(d).decode()]); stream.feed(d); last=time.time()
def text(): return '\n'.join(screen.display)
def mark(k,**x): marks.append(dict(t=round(time.time()-t0,3),k=k,**x)); print(marks[-1]['t'],k,str(x)[:100],flush=True)
def waiting(s):
    """Whether Claude Code still waits for a background agent: it says so, and no agent has reported back below that line."""
    lines=s.split('\n'); last=lambda start,words: max([i for i,l in enumerate(lines) if l.startswith(start) and all(w in l for w in words)],default=-1)
    return last('✻ ',['Waiting for','background'])>max(last('⏺ Agent "',['finished']),last('✻ ',['done']))
def settle(limit=900):  # building and testing can take minutes
    end=time.time()+limit; calm=0
    while time.time()<end:
        pump(0.5); s=text()
        if 'Trust this' in s and not marks:  # only as the first thing on screen: replies can say it too
            mark('trust'); os.write(fd,b'\x1b[B'); pump(0.6); os.write(fd,b'\r'); pump(1.5); continue
        if 'Do you want to' in s and '1. Yes' in s: mark('allow'); os.write(fd,b'\r'); pump(1); calm=0; continue
        if 'Submit answers' in s:  # the last page of a question menu
            pump(0.8); mark('submit',screen=text()); os.write(fd,b'\r'); pump(1.2); calm=0; continue
        if 'space to toggle' in s:  # a menu with tick boxes: tick the first choice, then go to the next page
            pump(0.8); mark('question',screen=text()); pump(0.4); os.write(fd,b' '); pump(0.8); os.write(fd,b'\x1b[C'); pump(1.2); calm=0; continue
        if 'enter to select' in s or 'enter to confirm' in s or 'enter to submit' in s.lower():
            pump(0.8); mark('question',screen=text()); pump(0.4); os.write(fd,b'\r'); pump(1.2); calm=0; continue
        calm=0 if waiting(s) or 'esc to interrupt' in s or 'esc to cancel' in s or ('Trust' in s and not marks and time.time()-t0<30) else calm+1  # an open menu is not an answer
        if calm>=8 and ('done' in s or 'Worked' in s or ' for ' in s): return True
    return False
pump(4); ok=settle(); mark('answer',ok=ok,screen=text())
def built():
    """What the project gained outside AI Advisor's own records."""
    lines=subprocess.run(['git','status','--porcelain','-uall'],cwd=os.path.join(clone,'demo/.workspace/live/northwind'),capture_output=True,text=True).stdout.splitlines()
    return [l[3:] for l in lines if not l[3:].startswith('.ai-advisor/') and '__pycache__' not in l]
again=os.environ.get('UNTIL_BUILT'); extra=2 if again else 0  # sent, at most twice, when nothing has been built after the last reply
while replies or (extra and not built()):
    if replies: r=replies.pop(0)
    else: r=again; extra-=1
    pump(0.5); mark('type',text=r)
    for ch in r: os.write(fd,ch.encode()); pump(0.03)
    pump(0.6); os.write(fd,b'\r'); mark('send'); pump(3); ok=settle(); mark('answer',ok=ok,screen=text())
json.dump({'w':W,'h':H,'events':ev,'marks':marks,'built':built()},open(out,'w')); os.kill(pid,signal.SIGTERM)

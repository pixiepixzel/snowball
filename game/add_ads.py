# Builds the shipped Avalanche Run from game/base (the game as made in the claude.ai artifact).
# Since 1.3.0 the artifact has its own AdMob code (revive, double coins, balloon chest,
# consent and the "Ad privacy choices" button), so this script now only:
#   - points the ad units at the real AdMob units (release) or Google's test unit (test),
#     including the Balloon chest unit, which the artifact fills with a placeholder;
#   - adds Google Play Games cloud save and its Settings rows;
#   - adds the version label to Settings.
# The ad and cloud-save code only runs inside the Android app (Capacitor, which provides
# the AdMob and CloudSave plugins); on the website those buttons stay hidden.
# Usage: python -X utf8 game/add_ads.py game/base <output dir> <test|release>
#   test    = Google's test ad unit (for trying the app);  release = the real ad units.
# Every anchor must match exactly once, so a changed base game fails loudly instead of
# being patched in the wrong place. Bump VERSION with each app release.
import os, re, sys

SRC, OUT, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
assert MODE in ('test', 'release')
VERSION = '1.3.0'

js = open(os.path.join(SRC, 'game.js'), encoding='utf-8').read()
html = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()


def rep(s, a, b):
    assert s.count(a) == 1, (a[:70], s.count(a))
    return s.replace(a, b)


# ---------------------------------------------------------------- ad units
REAL = {'revive': 'ca-app-pub-7526883938184423/9418359742',
        'double': 'ca-app-pub-7526883938184423/7423906742',
        'chest': 'ca-app-pub-7526883938184423/6666011810'}
TEST = 'ca-app-pub-3940256099942544/5224354917'  # Google's sample rewarded unit
IDS = REAL if MODE == 'release' else {k: TEST for k in REAL}
js = re.sub(r'var ADS=\{ids:\{revive:"[^"]*",double:"[^"]*",chest:"[^"]*"\}', lambda m: 'var ADS={ids:{%s}' % ','.join('%s:"%s"' % (k, v) for k, v in IDS.items()), js, count=1)
assert all(v in js for v in IDS.values()), 'ad unit ids not replaced'

# ---------------------------------------------------------------- cloud save module
# Google Play Games saved games, through the app's own CloudSave plugin (Android only).
# The whole save is the one localStorage entry "snowball.save"; the cloud copy is
# {v:1, t:<ms>, s:<that JSON string>}. Rules:
#  - nothing is uploaded until the first sync of the session has compared both copies,
#    so a fresh install can never overwrite real progress in the cloud;
#  - if the cloud copy is further along (XP, then worlds, then coins) the player chooses;
#    on a device with no progress yet, "Not now" leaves the cloud copy untouched;
#  - after that, every save is uploaded at most every 20 s, and straight away when the
#    app goes to the background.
CLOUD = r'''var CLD={k:"avalanche-run-save",on:!1,name:"",ready:!1,busy:!1,put:!1,dirty:!1,t:0,fails:0,started:!1,pend:null};
function cldP(){return CAPP("CloudSave")}
function cldL(){try{return localStorage.getItem("snowball.save")||""}catch(e){return""}}
function cldJ(s){try{let o=s?JSON.parse(s):null;return o&&typeof o=="object"&&!Array.isArray(o)?o:null}catch(e){return null}}
function cldI(o){o=o||{};return{xp:+o.xp||0,r:+o.reached||0,c:+o.coins||0}}
function cldAhead(a,b){return a.xp!==b.xp?a.xp>b.xp:a.r!==b.r?a.r>b.r:a.c>b.c}
function cldFresh(i){return i.xp<=0&&i.r<=0}
function cldSum(i){let v=1;try{v=BC(i.xp).level}catch(e){}return`Level ${v} · ${Math.floor(i.c).toLocaleString("en-US")} coins`}
function cldSet(s){CLD.on=!!(s&&s.signedIn);CLD.name=s&&s.name||""}
function cldUI(){let P=cldP(),b=document.getElementById("set-cloud"),n=document.getElementById("cld-n");for(let id of["cld-t","cld-g","cld-n"]){let e=document.getElementById(id);e&&(e.hidden=!P)}if(!P||!b||!n)return;b.textContent=CLD.busy?"Cloud save: syncing…":CLD.on?"Cloud save: on":"Turn on cloud save";n.textContent=CLD.on?`Your progress is saved to ${CLD.name?CLD.name+"'s":"your"} Google Play Games account. Tap above to save now.`:"Sign in to Google Play Games to keep your progress safe if you change or reset your device."}
async function cldStart(){let P=cldP();if(!P||CLD.started)return;CLD.started=!0;cldUI();try{cldSet(await P.status())}catch(e){}cldUI();CLD.on&&cldSync(!1)}
async function cldSync(m){let P=cldP();if(!P||!CLD.on||CLD.busy)return;CLD.busy=!0;cldUI();let ok=!0;try{let r=await P.load({name:CLD.k}),c=cldJ(r&&r.data),cs=c&&typeof c.s=="string"?c.s:"",L=cldL();if(cs&&cs!==L){let co=cldJ(cs),ci=cldI(co),li=cldI(cldJ(L));if(co&&cldAhead(ci,li)){CLD.busy=!1;cldUI();cldAsk(cs,ci,li);return}}CLD.ready=!0;CLD.dirty=CLD.dirty||cs!==L||m;await cldPut(!0)}catch(e){ok=!1}CLD.busy=!1;cldUI();m&&SMSG(ok?"Progress saved to Google Play Games.":"Couldn't reach Google Play Games. Try again later.")}
async function cldPut(f){let P=cldP();if(!P||!CLD.on||!CLD.ready||CLD.put||!CLD.dirty||CLD.busy&&!f)return;let L=cldL();if(!L)return;CLD.put=!0;CLD.dirty=!1;clearTimeout(CLD.t);CLD.t=0;try{await P.save({name:CLD.k,data:JSON.stringify({v:1,t:Date.now(),s:L}),description:cldSum(cldI(cldJ(L)))});CLD.fails=0}catch(e){CLD.dirty=!0;CLD.fails++}CLD.put=!1;CLD.dirty&&cldSoon()}
function cldSoon(){if(!CLD.ready||CLD.t)return;CLD.t=setTimeout(()=>{CLD.t=0;cldPut()},document.hidden?60:2e4*Math.min(1+CLD.fails,15))}
function cldDirty(){CLD.dirty=!0;cldSoon()}
function cldAsk(cs,ci,li){let S=document.getElementById("cld-ask");if(!S)return;let f=cldFresh(li);document.getElementById("cld-sub").textContent=f?`Your Google Play Games account has saved progress: ${cldSum(ci)}.`:`Cloud save: ${cldSum(ci)}\nThis device: ${cldSum(li)}`;document.getElementById("cld-keep").textContent=f?"Not now":"Keep this device's progress";CLD.pend={cs:cs,f:f};S.classList.remove("hidden")}
async function cldTap(){let P=cldP();if(!P||CLD.busy)return;if(!CLD.on){try{cldSet(await P.signIn())}catch(e){}cldUI();if(!CLD.on){SMSG("Couldn't sign in to Google Play Games.");return}}cldSync(!0)}
document.addEventListener("click",ev=>{let b=ev.target&&ev.target.closest&&ev.target.closest("#cld-use,#cld-keep,#set-cloud");if(!b)return;if(b.id==="set-cloud"){cldTap();return}let p=CLD.pend,S=document.getElementById("cld-ask");S&&S.classList.add("hidden");CLD.pend=null;if(!p)return;if(b.id==="cld-use"){window.__nosv=1;try{localStorage.setItem("snowball.save",p.cs)}catch(e){}location.reload();return}if(!p.f){CLD.ready=!0;CLD.dirty=!0;cldPut()}cldUI()});
document.addEventListener("visibilitychange",()=>{document.hidden&&CLD.ready&&CLD.dirty&&(clearTimeout(CLD.t),CLD.t=0,setTimeout(()=>cldPut(),60))});
NATV()&&setTimeout(cldStart,2500);
'''

js = rep(js, 'function NATV(){', CLOUD + 'function NATV(){')
# Every save write marks the cloud copy out of date.
js = rep(js, 'function ZC(e){try{localStorage.setItem(WC,JSON.stringify(e))}catch{}}',
         'function ZC(e){try{localStorage.setItem(WC,JSON.stringify(e))}catch{}typeof cldDirty=="function"&&cldDirty()}')
# ---------------------------------------------------------------- page
# Cloud save group in Settings (shown only in the app).
html = rep(html, '<div class="sg-t">More</div>',
           '<div id="cld-t" class="sg-t" hidden>Cloud save</div>\n'
           '<div id="cld-g" class="sg" hidden>\n<button id="set-cloud" class="switch go" type="button">Turn on cloud save</button>\n</div>\n'
           '<div id="cld-n" class="sg-n" hidden></div>\n'
           '<div class="sg-t">More</div>')
html = rep(html, '<div class="set-foot">Avalanche Run · Bleep Bloop Studios</div>',
           '<div id="set-ver" class="set-foot">Avalanche Run v%s · Bleep Bloop Studios</div>' % VERSION)
# "Cloud save found" prompt, styled like the "Keep rolling?" card.
html = rep(html, '<section id="tn" class="screen hidden">',
           '<section id="cld-ask" class="screen hidden" style="z-index:30;background:#0e1d3366;-webkit-backdrop-filter:blur(4px);backdrop-filter:blur(4px);justify-content:center">'
           '<div class="card"><h2>Cloud save found</h2><div id="cld-sub" class="sub" style="white-space:pre-line;text-align:center"></div>'
           '<button id="cld-use" class="btn" type="button">Use cloud save</button>'
           '<button id="cld-keep" class="btn alt" type="button">Keep this device\'s progress</button></div></section>'
           '<section id="tn" class="screen hidden">')
# Settings rows use display:flex, which would beat the hidden attribute; plus the cloud row's icon.
ICON = 'url("data:image/svg+xml,%%3Csvg%%20xmlns%%3D%%22http%%3A%%2F%%2Fwww.w3.org%%2F2000%%2Fsvg%%22%%20viewBox%%3D%%220%%200%%2024%%2024%%22%%20fill%%3D%%22none%%22%%20stroke%%3D%%22%%23fff%%22%%20stroke-width%%3D%%222.3%%22%%20stroke-linecap%%3D%%22round%%22%%20stroke-linejoin%%3D%%22round%%22%%3E%s%%3C%%2Fsvg%%3E")'
CLOUDI = ICON % '%3Cpath%20d%3D%22M7%2018.5h10.2a4%204%200%200%200%20.6-7.95A5.6%205.6%200%200%200%206.9%209.6%204.5%204.5%200%200%200%207%2018.5z%22%20fill%3D%22%23fff%22%20stroke%3D%22none%22%2F%3E'
CSS = ('#cld-t[hidden],#cld-g[hidden],#cld-n[hidden]{display:none!important}\n'
       '#settings .sg>#set-cloud{--c:#3b82f6;--ic:%s}\n') % CLOUDI
html = rep(html, '</head>', '<style>\n' + CSS + '</style>\n</head>')

os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'game.js'), 'w', encoding='utf-8', newline='\n').write(js)
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8', newline='\n').write(html)
print('wrote', OUT, MODE, len(js), len(html))

# Builds the shipped Avalanche Run from game/base (the game as made in the claude.ai artifact):
# adds AdMob rewarded ads (revive + double coins), the UK/EU/US-state consent flow,
# a "Privacy choices" button, Google Play Games cloud save and the version label.
# The ad and cloud-save code only runs inside the Android app (Capacitor, which provides
# the AdMob and CloudSave plugins); on the website those buttons stay hidden.
# Usage: python -X utf8 game/add_ads.py game/base <output dir> <test|release>
#   test    = Google's test ad unit (for trying the app);  release = the real ad units.
# Every anchor must match exactly once, so a changed base game fails loudly instead of
# being patched in the wrong place. Bump VERSION with each app release.
import os, sys

SRC, OUT, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
assert MODE in ('test', 'release')
VERSION = '1.2.0'

js = open(os.path.join(SRC, 'game.js'), encoding='utf-8').read()
html = open(os.path.join(SRC, 'index.html'), encoding='utf-8').read()


def rep(s, a, b):
    assert s.count(a) == 1, (a[:70], s.count(a))
    return s.replace(a, b)


# ---------------------------------------------------------------- ad module
ADS = r'''var ADM_TEST=%s,ADM_REVIVE="ca-app-pub-7526883938184423/9418359742",ADM_DOUBLE="ca-app-pub-7526883938184423/7423906742",ADM_TEST_ID="ca-app-pub-3940256099942544/5224354917",admG=null,admOk=!1,admBusy=!1,admStarted=!1,admLoaded={};
function admP(){return CAPP("AdMob")}
function admId(k){return ADM_TEST?ADM_TEST_ID:k}
function admPriv(c){let b=document.getElementById("set-privacy");b&&(b.hidden=!(c&&c.privacyOptionsRequirementStatus==="REQUIRED"))}
async function admStart(){if(admStarted)return;admStarted=!0;let A=admP();if(!A)return;try{let c=await A.requestConsentInfo();if(c.isConsentFormAvailable&&c.status==="REQUIRED")c=await A.showConsentForm();admPriv(c);if(!c.canRequestAds){admStarted=!1;return}await A.initialize({maxAdContentRating:"ParentalGuidance"});admOk=!0;admLoad(ADM_REVIVE);admLoad(ADM_DOUBLE)}catch(e){admStarted=!1}}
async function admLoad(k){let A=admP();if(!A||!admOk||admLoaded[k]===1||admLoaded[k]===2)return;admLoaded[k]=1;try{await A.prepareRewardVideoAd({adId:admId(k),isTesting:ADM_TEST});admLoaded[k]=2}catch(e){admLoaded[k]=0;setTimeout(()=>admLoad(k),6e4)}}
function admReady(k){return!!admP()&&admOk&&admLoaded[k]===2&&!admBusy}
async function admShow(k,cb){let A=admP();if(!admReady(k)){cb(!1);return}admBusy=!0,admLoaded[k]=0;let got=!1,done=!1,hs=[],fin=()=>{if(done)return;done=!0,admBusy=!1;for(let h of hs)try{h&&h.remove&&h.remove()}catch(e){}cb(got);setTimeout(()=>admLoad(k),500)};try{hs.push(await A.addListener("onRewardedVideoAdReward",()=>{got=!0}));hs.push(await A.addListener("onRewardedVideoAdDismissed",()=>setTimeout(fin,60)));hs.push(await A.addListener("onRewardedVideoAdFailedToShow",fin));await A.showRewardVideoAd({adId:admId(k)})}catch(e){fin()}}
function admOffer(g,n){admG=g;let y=document.getElementById("cont-yes"),a=document.getElementById("cont-ad");y&&(y.hidden=g.save.coins<n);a&&(a.hidden=!admReady(ADM_REVIVE),a.disabled=!1)}
function admDbl(e){let b=document.getElementById("end-dbl");if(!b)return;let g=admG,c=e&&e.coins>0?e.coins:0;b._c=c,b.disabled=!1,b.textContent=`▶ Watch ad: double coins (+${c.toLocaleString("en-US")})`,b.hidden=!(c>0&&g&&g.keepScores&&!g.autoplay&&admReady(ADM_DOUBLE))}
async function admPrivShow(){let A=admP();if(!A)return;try{await A.showPrivacyOptionsForm();let c=await A.requestConsentInfo();admPriv(c);c.canRequestAds&&!admOk&&admStart()}catch(e){}}
document.addEventListener("click",ev=>{let b=ev.target&&ev.target.closest&&ev.target.closest("#cont-ad,#end-dbl,#set-privacy");if(!b||b.disabled)return;let g=admG;if(b.id==="cont-ad"){if(!g||g.state!=="offer")return;clearInterval(g.contTimer),b.disabled=!0;admShow(ADM_REVIVE,got=>{b.disabled=!1;if(g.state!=="offer")return;got?(g.adFree=!0,g.xContinue()):g.xNoContinue()})}else if(b.id==="end-dbl"){let c=b._c|0;if(!g||!c)return;b.disabled=!0;admShow(ADM_DOUBLE,got=>{if(!got){b.disabled=!1,b.hidden=!admReady(ADM_DOUBLE);return}g.save.coins+=c,ZC(g.save),g.ui.setCoins(g.save.coins);let ec=document.getElementById("end-coins"),et=document.getElementById("end-total");ec&&(ec.textContent=`+${(2*c).toLocaleString("en-US")} coins (doubled!)`),et&&(et.textContent=g.save.coins.toLocaleString("en-US")),b.hidden=!0,b._c=0})}else admPrivShow()});
NATV()&&setTimeout(admStart,1500);
''' % ('!0' if MODE == 'test' else '!1')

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

js = rep(js, 'function NATV(){', ADS + CLOUD + 'function NATV(){')
# Every save write marks the cloud copy out of date.
js = rep(js, 'function ZC(e){try{localStorage.setItem(WC,JSON.stringify(e))}catch{}}',
         'function ZC(e){try{localStorage.setItem(WC,JSON.stringify(e))}catch{}typeof cldDirty=="function"&&cldDirty()}')
# Remember the game object for the end-screen button.
js = rep(js, 'function RVF(g){try{', 'function RVF(g){admG=g;try{')
# Offer the revive when the player can pay OR an ad is ready.
js = rep(js, 'this.stats.walls>0&&this.save.coins>=n){this.state="offer"',
         'this.stats.walls>0&&(this.save.coins>=n||admReady(ADM_REVIVE))){this.state="offer"')
js = rep(js, 'document.getElementById("continue").classList.remove("hidden");',
         'document.getElementById("continue").classList.remove("hidden"),admOffer(this,n);')
# A revive paid for by an ad costs no coins.
js = rep(js, 'this.save.coins<this.contCost){this.finish();return}',
         '!this.adFree&&this.save.coins<this.contCost){this.finish();return}')
js = rep(js, 'this.save.coins-=this.contCost,ZC(this.save),this.ui.setCoins(this.save.coins),',
         'this.adFree?this.adFree=!1:(this.save.coins-=this.contCost,ZC(this.save),this.ui.setCoins(this.save.coins)),')
# Offer "double coins" on the end screen.
END = '$(`end-coins`).textContent=e.coins===null?`Practice run: no coins`:`+${e.coins.toLocaleString(`en-US`)} coins`,'
js = rep(js, END, END + 'admDbl(e),')

# ---------------------------------------------------------------- page
YES = '<button id="cont-yes" class="btn" type="button">Continue <span class="coins"><i></i><b id="cont-cost">100</b></span></button>'
html = rep(html, YES, YES + '\n            <button id="cont-ad" class="btn alt" type="button" hidden>▶ Watch ad to continue</button>')
html = rep(html, '<div id="end-coins" class="earned"></div>',
           '<div id="end-coins" class="earned"></div>\n                <button id="end-dbl" class="btn alt" type="button" hidden>▶ Watch ad: double coins</button>')
html = rep(html, '<button id="set-rate" class="switch go" type="button">Rate us</button>',
           '<button id="set-rate" class="switch go" type="button">Rate us</button>\n<button id="set-privacy" class="switch go" type="button" hidden>Privacy choices</button>')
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
# Settings rows use display:flex, which would beat the hidden attribute; plus icons for the new rows.
ICON = 'url("data:image/svg+xml,%%3Csvg%%20xmlns%%3D%%22http%%3A%%2F%%2Fwww.w3.org%%2F2000%%2Fsvg%%22%%20viewBox%%3D%%220%%200%%2024%%2024%%22%%20fill%%3D%%22none%%22%%20stroke%%3D%%22%%23fff%%22%%20stroke-width%%3D%%222.3%%22%%20stroke-linecap%%3D%%22round%%22%%20stroke-linejoin%%3D%%22round%%22%%3E%s%%3C%%2Fsvg%%3E")'
SHIELD = ICON % '%3Cpath%20d%3D%22M12%203.2l7%202.8v5.3c0%204.4-3%207.9-7%209.5-4-1.6-7-5.1-7-9.5V6z%22%2F%3E%3Cpath%20d%3D%22M8.8%2012.2l2.2%202.2%204.2-4.4%22%2F%3E'
CLOUDI = ICON % '%3Cpath%20d%3D%22M7%2018.5h10.2a4%204%200%200%200%20.6-7.95A5.6%205.6%200%200%200%206.9%209.6%204.5%204.5%200%200%200%207%2018.5z%22%20fill%3D%22%23fff%22%20stroke%3D%22none%22%2F%3E'
CSS = ('#cont-ad[hidden],#end-dbl[hidden],#set-privacy[hidden],#cld-t[hidden],#cld-g[hidden],#cld-n[hidden]{display:none!important}\n'
       '#settings .sg>#set-privacy{--c:#10b981;--ic:%s}\n#settings .sg>#set-cloud{--c:#3b82f6;--ic:%s}\n') % (SHIELD, CLOUDI)
html = rep(html, '</head>', '<style>\n' + CSS + '</style>\n</head>')

os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'game.js'), 'w', encoding='utf-8', newline='\n').write(js)
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8', newline='\n').write(html)
print('wrote', OUT, MODE, len(js), len(html))

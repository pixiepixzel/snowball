# Builds the shipped Avalanche Run from game/base (the game as made in the claude.ai artifact):
# adds AdMob rewarded ads (revive + double coins), the UK/EU consent flow,
# a "Privacy choices" button and the version label. The ad code only runs inside the
# Android app (Capacitor); on the website every ad button stays hidden.
# Usage: python -X utf8 game/add_ads.py game/base <output dir> <test|release>
#   test    = Google's test ad unit (for trying the app);  release = the real ad units.
# Every anchor must match exactly once, so a changed base game fails loudly instead of
# being patched in the wrong place. Bump VERSION with each app release.
import os, sys

SRC, OUT, MODE = sys.argv[1], sys.argv[2], sys.argv[3]
assert MODE in ('test', 'release')
VERSION = '1.1.0'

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

js = rep(js, 'function NATV(){', ADS + 'function NATV(){')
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
html = rep(html, '<button id="set-rate" class="switch" type="button">Rate us</button>',
           '<button id="set-rate" class="switch" type="button">Rate us</button> <button id="set-privacy" class="switch" type="button" hidden>Privacy choices</button>')
html = rep(html, '<button id="settings-close" class="btn alt" type="button">Done</button>',
           '<button id="settings-close" class="btn alt" type="button">Done</button>\n            <div id="set-ver" class="set-msg" style="opacity:.7;margin-top:2px">Avalanche Run v%s</div>' % VERSION)

os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'game.js'), 'w', encoding='utf-8', newline='\n').write(js)
open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8', newline='\n').write(html)
print('wrote', OUT, MODE, len(js), len(html))

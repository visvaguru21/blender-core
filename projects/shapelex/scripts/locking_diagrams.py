"""Mechanism-specific conceptual SVG plates. No geometry or fit certification.

Each supported recipe has explicit geometry; unknown recipes fail publication.
Orange identifies the retention element, blue its mate and grey the supporting
body. Motion arrows are explanatory, not a simulated kinematic trajectory.
"""
import html

ORANGE='#ff7a1a'; BLUE='#2563eb'; GREY='#d9e1e8'; DARK='#334155'

def rect(x,y,w,h,fill=GREY,rx=3):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{DARK}" stroke-width="2"/>'
def path(d,fill='none',stroke=DARK,width=3,dash=''):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"'+(f' stroke-dasharray="{dash}"' if dash else '')+'/>'
def circle(x,y,r,fill=ORANGE):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{DARK}" stroke-width="2"/>'
def text(x,y,value,size=12):
    return f'<text x="{x}" y="{y}" text-anchor="middle" style="font-size:{size}px;font-weight:600">{html.escape(value)}</text>'
def coil(x,y,n=8,step=8):
    return path('M'+f'{x} {y} '+' '.join(f'l{step/2} -12 l{step/2} 24' for _ in range(n))+f'l{step/2} -12',stroke=ORANGE,width=3)
def teeth(x,y,n=8,step=14):
    return ' '.join(f'L{x+i*step} {y} l{step} -12 v12' for i in range(n))
def arrow(d):
    return f'<path d="{d}" fill="none" stroke="{ORANGE}" stroke-width="3" marker-end="url(#lock-motion)"/>'

RECIPES = {
'clasp-barrel','clasp-box','clasp-ring','gravity','hook-bolt','hasp','hook-eye','seal','tear-tab',
'snap','snap-double','snap-l','snap-s','ball-socket','bead','snap-ring','barb','hinge-latch',
'quarter','bayonet','j-slot','ramp','push-turn','bayonet-detent','breech','interrupted','twist-head',
'draw','toggle','draw-adjust','draw-flex','draw-rotary','toggle-safety','draw-hidden',
'cam','compression','lift-turn','cam-adjust','multipoint',
'rotary','rotary-two','push-close','push-push','slam','paddle',
'bolt','barrel','flush','spring-bolt','ball-pin','index-pin','park-pin','detent-pin','lynch','wire-pin',
'spiral-ring','c-ring','hairpin','push-nut','safety-clip',
'ratchet','rack-ratchet','tie','tie-release','roller','sprag',
'eccentric','wedge','collet','collar','collar-lever','hold-down','cleat','jam-cleat','taper-bush','locking-rings',
'locknut','serrated-nut','tab-washer','safety-wire','adhesive','wedge-washer','captive-screw',
'buckle-side','buckle-center','buckle-cam','ladder','buckle-ratchet','gate','gate-screw','gate-twist',
'coupling-ball','coupling-cam','tube-collet','coupling-sleeve','slide-secondary',
'ball-catch','roller-catch','bullet','magnet','friction','hinge-detent',
'deadbolt','mortise','rim','pin-cylinder','wafer','lever-lock','disc-lock','tubular','dial-lock','keypad','padlock','key-cam',
'electromagnet','strike','solenoid','motor-bolt','electronic-latch','rfid',
'hirth','face-teeth','dovetail-clamp','hinge-pin','brake','parking'}


def mechanism(recipe):
    if recipe not in RECIPES: raise ValueError(f'Unsupported locking diagram: {recipe}')
    s=''
    if recipe.startswith('snap') or recipe in {'barb','hinge-latch','ball-socket','bead'}:
        if recipe=='ball-socket':
            s=rect(235,232,110,26)+circle(365,245,34)+path('M388 210 A48 48 0 1 1 388 280 L400 271 A35 35 0 1 0 400 219 Z',BLUE)+rect(448,232,95,26,BLUE)
        elif recipe in {'bead','snap-ring'}:
            s=rect(245,215,265,70,BLUE)+rect(255,230,235,40,'#fff')+path('M295 230 v-15 h28 v15 M295 270 v15 h28 v-15',ORANGE)+arrow('M275 190 H340')
            if recipe=='snap-ring': s+=path('M275 210 v20 M300 210 v20 M325 210 v20 M275 270 v20 M300 270 v20 M325 270 v20',stroke='#fff',width=4)
        elif recipe=='snap-double':
            s=rect(230,207,30,90)+path('M260 216 H435 l18 -20 v36 H270 M260 286 H435 l18 20 v-36 H270',ORANGE)+path('M452 185 H505 V318 H452 V297 H483 V209 H452 Z',BLUE)+arrow('M370 170 V203')+arrow('M370 330 V300')
        elif recipe=='hinge-latch':
            s=rect(255,262,260,40)+circle(285,260,9)+path('M285 250 H440 l25 -15 v43 h-25 v-13 H285 Z',ORANGE)+rect(465,268,26,34,BLUE)+arrow('M320 218 Q365 170 410 218')
        else:
            s=rect(235,265,50,58)+path('M440 205 H507 V304 H475 V238 H440 Z',BLUE)
            d={'snap-l':'M275 265 V200 H315 V250 H437 l28 -22 v51 h-40 V269 H275 Z',
               'snap-s':'M275 270 H338 V200 H300 V225 H410 V251 H437 l28 -22 v50 h-40 V271 H362 V224 H325 V245 H275 Z',
               'barb':'M275 266 H420 l40 -22 v45 l-40 -14 H275 Z'}.get(recipe,'M275 266 H429 l31 -22 v45 h-31 v-13 H275 Z')
            s+=path(d,ORANGE)+arrow('M377 208 V250')
    elif recipe in {'quarter','bayonet','j-slot','ramp','push-turn','bayonet-detent','breech','interrupted','twist-head'}:
        if recipe in {'breech','interrupted','twist-head','quarter'}:
            s=circle(385,245,82,BLUE)+circle(385,245,58,'#fff')
            for a in range(0,360,90):
                s+=f'<g transform="rotate({a} 385 245)">'+rect(378,165,35,34,ORANGE)+'</g>'
            if recipe=='twist-head': s+=rect(326,231,118,28,ORANGE)+rect(372,215,26,60,ORANGE)
            elif recipe=='quarter': s+=circle(385,245,28)+path('M365 245 h40')
            elif recipe=='interrupted':
                for a in range(0,360,90):s+=f'<g transform="rotate({a} 385 245)">'+path('M382 170 l25 6 M382 180 l25 6 M382 190 l25 6',stroke='#fff')+'</g>'
            s+=arrow('M460 175 Q515 225 466 285')
        else:
            s=rect(260,175,245,145,BLUE)
            track={'j-slot':'M310 175 V276 Q310 293 330 293 H432 V268',
                   'ramp':'M310 175 V275 L452 228',
                   'push-turn':'M310 175 V285 H450 V263'}.get(recipe,'M310 175 V266 H451')
            pin_x, pin_y = {'j-slot': (432, 274), 'ramp': (418, 239), 'push-turn': (450, 274)}.get(recipe, (418, 266))
            s+=path(track,stroke='#fff',width=20)+circle(pin_x,pin_y,9)+arrow('M326 238 H391')
            if recipe=='bayonet-detent':s+=circle(452,270,6,BLUE)+coil(460,293,n=3,step=8)
            if recipe=='push-turn':s+=arrow('M365 205 V244')
    elif recipe in {'draw','toggle','draw-adjust','draw-flex','draw-rotary','toggle-safety','draw-hidden','hold-down'}:
        s=rect(245,285,120,28)+rect(475,270,48,42,BLUE)+circle(278,272,9)
        if recipe=='hold-down':
            s+=rect(455,270,55,14,ORANGE)+path('M278 272 L347 227 L473 249 M347 227 L320 190',stroke=ORANGE,width=12)+circle(347,227,7)+path('M278 272 L473 249',dash='5 5')
        elif recipe=='draw-flex':s+=path('M280 274 Q375 206 484 273 v-35 h28 v53 H484',stroke=ORANGE,width=15)
        elif recipe=='draw-rotary':s+=circle(307,252,30)+path('M305 252 L407 248 L485 269 v-31 h24',stroke=ORANGE,width=9)+arrow('M265 200 Q323 166 355 215')
        else:
            s+=path('M278 272 L342 250 L407 271 H485 v-32 h25',stroke=ORANGE,width=9)+circle(342,250,7)+path('M342 250 L365 197',stroke=ORANGE,width=12)+path('M278 272 H484',dash='5 5')+arrow('M397 187 Q420 214 375 235')
            if recipe=='draw-adjust':s+=path('M410 265 l5 14 m5 -14 l5 14 m5 -14 l5 14 m5 -14 l5 14')
            if recipe=='toggle-safety':s+=path('M353 235 l27 10 v30 h-20 Z',BLUE)
            if recipe=='draw-hidden':s+=rect(240,170,285,20)+path('M243 300 H520',dash='5 4')
    elif recipe in {'cam','compression','lift-turn','cam-adjust','key-cam','eccentric'}:
        s=rect(278,180,24,140)+rect(472,180,24,140,BLUE)+circle(332,243,27)+path('M332 231 H483 V262 H332 Z',ORANGE)+circle(332,243,7,DARK)+arrow('M394 192 Q450 177 480 215')
        if recipe in {'compression','lift-turn'}:s+=path('M432 231 l45 -18 v20',BLUE)+arrow('M280 340 H331')
        if recipe=='lift-turn':s+=path('M315 235 L279 209',stroke=ORANGE,width=10)
        if recipe=='cam-adjust':s+=path('M428 220 v50 M438 220 v50')+circle(433,284,10)
        if recipe=='key-cam':s+=path('M326 235 a7 7 0 1 1 12 0 l4 17 h-20 Z',DARK)
        if recipe=='eccentric':s=circle(390,253,60)+circle(374,243,8,DARK)+path('M375 243 L470 188',stroke=ORANGE,width=16)+rect(285,315,230,20,BLUE)
    elif recipe=='multipoint':
        s=rect(355,145,65,195)+circle(388,245,20)+path('M388 245 V164 M388 245 V323',stroke=ORANGE,width=10)+rect(367,132,42,26,BLUE)+rect(367,334,42,26,BLUE)+path('M388 245 h70',stroke=ORANGE,width=10)+arrow('M325 215 V165')+arrow('M445 285 V330')
    elif recipe in {'rotary','rotary-two','parking','ratchet'}:
        s=circle(372,247,75,GREY)
        if recipe in {'rotary','rotary-two'}:
            s+=path('M350 184 A67 67 0 1 0 435 215 L405 225 A33 33 0 1 1 376 217 L350 217 Z',ORANGE)+circle(417,211,15,BLUE)+path('M435 265 l42 16 26 -45 -18 -11 -16 33 -35 -15 Z',BLUE)+circle(479,277,8,DARK)
            if recipe=='rotary-two':s+=path('M420 280 l9 10 -17 12',stroke='#fff',width=6)
        else:
            for a in range(0,360,30): s+=f'<g transform="rotate({a} 372 247)">'+path('M365 171 l24 -8 -6 26',ORANGE)+'</g>'
            s+=path('M430 199 L475 214 L497 179',stroke=BLUE,width=10)+circle(475,214,7)
        s+=arrow('M487 302 Q520 273 505 249')
    elif recipe in {'push-close','slam','paddle','push-push','electronic-latch','slide-secondary'}:
        s=rect(250,217,154,78)+rect(470,204,34,105,BLUE)+rect(348,235,109,36,ORANGE)+coil(270,254,n=6,step=8)
        if recipe in {'slam','push-close'}:s+=path('M428 235 l37 18 -37 18 Z',ORANGE)
        if recipe=='push-push':s+=path('M286 226 l12 15 -12 18 12 18',stroke=BLUE,width=5)+circle(302,254,6)
        if recipe=='paddle':s+=path('M272 215 l40 -30 30 25 -20 10 Z',ORANGE)
        if recipe=='electronic-latch':s+=rect(252,180,55,28,BLUE)+path('M280 208 V234')
        if recipe=='slide-secondary':s+=rect(409,272,32,30,BLUE)+arrow('M444 319 H405')
        else:s+=arrow('M432 315 H376')
    elif recipe in {'bolt','barrel','flush','spring-bolt','deadbolt','mortise','rim','solenoid','motor-bolt'}:
        s=rect(250,203,163,100)+rect(475,208,30,90,BLUE)+rect(277,234,215,37,ORANGE)+rect(291,214,21,54)
        if recipe=='barrel':s+=rect(275,227,48,50)+rect(369,227,43,50)+rect(332,201,14,35,ORANGE)
        if recipe=='flush':s+=rect(264,209,27,83,'#fff')+path('M275 215 v68',stroke=ORANGE,width=7)
        if recipe=='spring-bolt':s+=coil(310,252,n=9,step=8)
        if recipe in {'deadbolt','mortise','rim'}:
            s+=circle(321,289,10,DARK)
            if recipe=='mortise':s+=rect(414,189,12,123)+path('M234 186 H436 V317 H234 Z',dash='6 4')
            if recipe=='rim':s+=circle(268,217,4,DARK)+circle(394,289,4,DARK)
        if recipe=='solenoid':s+=coil(294,253,n=11,step=8)+path('M282 253 v60 h-35',stroke=BLUE)
        if recipe=='motor-bolt':s+=circle(304,181,22,BLUE)+path('M304 202 V224 M335 235 l6 36 m6 -36 l6 36 m6 -36 l6 36')
        s+=arrow('M439 327 H362')
    elif recipe in {'ball-pin','detent-pin','index-pin','park-pin','lynch','wire-pin'}:
        s=rect(325,190,35,120,BLUE)+rect(437,190,35,120,BLUE)+rect(267,237,230,26,ORANGE)+rect(251,224,22,53,ORANGE)
        if recipe in {'ball-pin','detent-pin'}:
            s+=circle(481,234,7)+circle(481,266,7)
            if recipe=='ball-pin':s+=rect(231,241,36,16,BLUE)+path('M267 249 H481',stroke=DARK,width=2)+arrow('M199 249 H232')
            else:s+=coil(400,250,n=4,step=8)
        if recipe in {'index-pin','park-pin'}:
            s+=coil(284,250,n=5,step=8)+circle(454,209,8,'#fff')+circle(454,288,8,'#fff')
            if recipe=='park-pin':s+=path('M244 231 v-36 h28 v15',BLUE)
        if recipe in {'lynch','wire-pin'}:
            s+=circle(483,250,6,DARK)+path('M483 250 Q544 173 528 302 Q501 351 274 274',stroke=BLUE,width=5)
            if recipe=='wire-pin':s+=path('M528 302 H483 V267',stroke=BLUE,width=5)
        s+=arrow('M307 331 H248')
    elif recipe in {'spiral-ring','c-ring','hairpin','push-nut','safety-clip','tab-washer','wedge-washer'}:
        if recipe=='hairpin':s=rect(320,213,180,60,BLUE)+path('M352 228 Q231 162 259 250 Q260 277 352 273 H518 M352 228 H518',stroke=ORANGE,width=7)+circle(460,250,7,DARK)
        else:
            s=circle(385,245,77,BLUE)+circle(385,245,47,'#fff')
            if recipe=='c-ring':s+=path('M349 183 A72 72 0 1 0 420 183 L414 204 A48 48 0 1 1 355 204 Z',ORANGE)
            elif recipe=='spiral-ring':s+=path('M387 188 C482 178 486 318 382 315 C290 311 299 172 389 177 C477 182 475 298 386 299 C327 299 325 204 389 205',stroke=ORANGE,width=9)
            elif recipe=='tab-washer':s+=rect(375,168,22,47,ORANGE)+path('M453 259 h35 v-48 h-20 v32 h-35 Z',ORANGE)
            elif recipe=='safety-clip':s+=path('M352 202 Q385 154 421 202 M352 202 V309 H421 V202',stroke=ORANGE,width=7)
            elif recipe=='wedge-washer':s+=path('M320 230 l25 -20 25 20 25 -20 25 20 25 -20 v30 l-25 20 -25 -20 -25 20 -25 -20 -25 20 Z',ORANGE)
            else:
                for a in range(0,360,45):s+=f'<g transform="rotate({a} 385 245)">'+path('M365 187 L385 220 L405 187 Z',ORANGE)+'</g>'
    elif recipe in {'rack-ratchet','tie','tie-release','buckle-ratchet'}:
        s=rect(247,268,284,29,BLUE)+path('M257 268 '+teeth(257,268,17,15),BLUE)+path('M374 215 L395 254 L416 217',stroke=ORANGE,width=10)+circle(414,212,9)
        if recipe in {'tie','tie-release'}:s+=path('M337 202 H459 V311 H337 Z',GREY)+path('M357 218 H439 V293 H357 Z','#fff')+path('M381 229 L397 263 L421 230',stroke=ORANGE,width=8)
        if recipe=='tie-release':s+=path('M421 230 L450 196',stroke=ORANGE,width=7)
        if recipe=='buckle-ratchet':s+=path('M414 212 L484 171',stroke=ORANGE,width=14)
        s+=arrow('M271 327 H337')
    elif recipe in {'roller','sprag'}:
        s=circle(385,245,87,BLUE)+circle(385,245,65,'#fff')+circle(385,245,42,GREY)
        for a in range(0,360,60):
            body=circle(385,190,13) if recipe=='roller' else path('M377 172 l21 9 -12 23 -13 -11 Z',ORANGE)
            s+=f'<g transform="rotate({a} 385 245)">{body}</g>'
        s+=arrow('M464 168 Q514 230 466 293')
    elif recipe in {'wedge','dovetail-clamp','collet','taper-bush','locking-rings','collar','collar-lever','tube-collet'}:
        if recipe in {'collar','collar-lever'}:
            s=circle(385,245,75,GREY)+circle(385,245,47,BLUE)+rect(376,169,19,31,'#fff')+rect(350,182,70,14,ORANGE)
            if recipe=='collar-lever':s+=path('M420 189 L479 150',stroke=ORANGE,width=12)
            else:s+=circle(346,188,10)
        elif recipe in {'wedge','dovetail-clamp'}:
            s=rect(254,287,266,28,BLUE)+rect(265,209,190,57)+path('M272 284 L461 238 V284 Z',ORANGE)+arrow('M496 322 H432')
            if recipe=='dovetail-clamp':s+=path('M281 214 l20 29 h122 l20 -29',stroke=BLUE,width=10)
        else:
            s=rect(244,234,285,30,BLUE)+path('M295 193 L450 218 V233 H299 Z',ORANGE)+path('M295 305 L450 280 V265 H299 Z',ORANGE)+path('M270 182 H467 V219 H451 M270 316 H467 V279 H451',stroke=DARK,width=12)+arrow('M518 206 H472')
            if recipe in {'collet','tube-collet'}:s+=path('M320 207 H383 M320 291 H383',stroke='#fff',width=5)
            if recipe=='tube-collet':s+=rect(457,219,24,62,ORANGE)
            if recipe=='locking-rings':s+=path('M341 185 L379 218 M341 313 L379 280',stroke=ORANGE,width=8)
    elif recipe in {'cleat','jam-cleat','buckle-cam','ladder','friction'}:
        s=rect(262,190,253,124)
        if recipe=='ladder':
            s+=rect(285,215,20,75,BLUE)+rect(375,215,20,75,BLUE)+rect(465,215,20,75,BLUE)+path('M236 278 H371 Q423 276 421 231 H311 Q275 231 310 252 H523',stroke=ORANGE,width=8)
        elif recipe=='jam-cleat':s+=path('M300 212 L380 283 H413 L485 212',stroke=BLUE,width=15)+path('M395 177 V284',stroke=ORANGE,width=10)
        elif recipe=='friction':s+=path('M290 210 Q350 254 292 294 M486 210 Q422 254 486 294',stroke=ORANGE,width=13)+rect(355,242,170,23,BLUE)
        else:
            s+=circle(346,228,32)+circle(436,228,32,BLUE)+path('M270 277 H525',stroke=ORANGE,width=9)+path('M341 252 l10 12 10 -12 M428 252 l10 12 10 -12')
            if recipe=='buckle-cam':s+=path('M346 228 L298 173',stroke=ORANGE,width=10)
            s+=arrow('M490 332 V300')
    elif recipe in {'locknut','serrated-nut','adhesive','captive-screw','safety-wire'}:
        s=rect(255,239,281,24,BLUE)+path('M346 200 H418 L443 245 L418 292 H346 L321 245 Z',GREY)+path('M355 233 l8 30 m8 -30 l8 30 m8 -30 l8 30 m8 -30 l8 30')
        if recipe=='locknut':s+=path('M370 226 l16 12 16 -12',stroke=ORANGE,width=10)
        if recipe=='serrated-nut':s+=rect(437,210,15,74,ORANGE)+path('M452 211 l10 7 -10 7 10 7 -10 7 10 7 -10 7 10 7 -10 7 10 7 -10 7',stroke=ORANGE)
        if recipe=='adhesive':s+=path('M353 239 H413 M353 263 H413',stroke=ORANGE,width=7)
        if recipe=='captive-screw':s+=rect(458,193,22,118,BLUE)+rect(454,229,31,7,ORANGE)+rect(454,265,31,7,ORANGE)
        if recipe=='safety-wire':s+=circle(352,206,5,'#fff')+circle(474,296,13,BLUE)+path('M352 206 L474 296 M357 206 L479 296',stroke=ORANGE,width=3)
    elif recipe in {'buckle-side','buckle-center'}:
        s=rect(385,194,130,112,BLUE)+rect(225,216,58,67)
        if recipe=='buckle-side':s+=path('M280 220 H365 l34 -13 v33 h-21 H284 M280 279 H365 l34 16 v-34 h-21 H284',ORANGE)+arrow('M338 175 V206')+arrow('M338 330 V299')
        else:s+=rect(280,235,149,25,ORANGE)+rect(436,213,44,75,ORANGE)+circle(414,248,8,'#fff')+arrow('M459 174 V207')
    elif recipe in {'gate','gate-screw','gate-twist'}:
        s=path('M351 176 C288 154 272 308 355 319 C423 328 473 241 429 190 L395 225',stroke=BLUE,width=16)+path('M352 182 L395 225',stroke=ORANGE,width=10)+circle(353,183,6)
        if recipe!='gate':
            s+=f'<g transform="rotate(45 375 205)">'+rect(361,184,29,44,ORANGE)+'</g>'
            if recipe=='gate-screw':s+=path('M361 193 l25 9 m-17 -1 l24 8 m-16 -1 l23 8')
            else:s+=arrow('M403 160 Q433 184 415 208')
    elif recipe in {'coupling-ball','coupling-sleeve','coupling-cam'}:
        s=rect(240,221,193,61,BLUE)+rect(402,236,144,31)+rect(346,199,110,27,ORANGE)+rect(346,279,110,27,ORANGE)
        if recipe=='coupling-cam':s+=path('M390 215 L428 151 M390 291 L428 351',stroke=ORANGE,width=10)+circle(391,215,9)+circle(391,291,9)
        else:s+=circle(416,232,9)+circle(416,271,9)+arrow('M322 175 H384')
        if recipe=='coupling-sleeve':s+=rect(332,194,19,116,ORANGE)
    elif recipe in {'ball-catch','roller-catch','bullet','hinge-detent','hinge-pin'}:
        if recipe in {'hinge-detent','hinge-pin'}:
            s=circle(386,246,57,BLUE)+path('M386 246 L486 172',stroke=DARK,width=18)+circle(386,246,10)+rect(286,240,64,16,ORANGE)+coil(263,248,n=3,step=8)
            s+=circle(346,217,6,'#fff')+circle(345,276,6,'#fff')
        elif recipe=='roller-catch':s=circle(355,215,28)+circle(355,281,28)+path('M440 231 L375 239 L354 248 L375 257 L440 265 Z',BLUE)
        else:
            s=rect(267,215,130,70)+coil(280,251,n=8,step=8)+circle(392,251,16)+path('M411 202 H451 V303 H411 v-32 l17 -20 -17 -20 Z',BLUE)
            if recipe=='bullet':s+=rect(368,235,24,32,ORANGE)
    elif recipe in {'magnet','electromagnet'}:
        s=rect(274,197,122,108,ORANGE)+rect(421,197,42,108,BLUE)+path('M396 219 H421 M396 282 H421',stroke=ORANGE,dash='4 4')
        if recipe=='electromagnet':s+=coil(288,251,n=10,step=8)+path('M294 262 V332 H250 M362 262 V332 H409',stroke=BLUE)+text(320,346,'POWER',10)
        else:s+=text(306,230,'N',18)+text(362,284,'S',18)
    elif recipe in {'pin-cylinder','wafer','disc-lock','tubular','lever-lock','dial-lock','keypad','padlock'}:
        if recipe=='padlock':s=rect(305,230,153,109)+path('M332 230 V193 A50 50 0 0 1 432 193 V230',stroke=ORANGE,width=18)+circle(382,277,12,DARK)+rect(378,284,8,22,DARK)
        elif recipe=='keypad':
            s=rect(325,155,126,190,BLUE)
            for x in [351,388,425]:
                for y in [184,218,252]:s+=circle(x,y,9)
            s+=rect(354,288,68,28,ORANGE)
        elif recipe=='tubular':
            s=circle(385,245,78,BLUE)+circle(385,245,47,GREY)+circle(385,245,26,'#fff')
            for a in range(0,360,45):s+=f'<g transform="rotate({a} 385 245)">'+circle(385,207,7)+'</g>'
        elif recipe=='dial-lock':
            s=rect(291,155,186,185)+circle(385,245,63,BLUE)+circle(385,245,36,ORANGE)+path('M385 185 V198')
            for a in range(0,360,30):s+=f'<g transform="rotate({a} 385 245)">'+path('M385 196 V204')+'</g>'
        elif recipe=='lever-lock':
            s=rect(269,179,242,140)+rect(277,276,225,22,BLUE)
            for i in range(4):s+=path(f'M{300+i*32} 275 v-60 q30 -30 41 6 l-10 54 Z',ORANGE)+circle(310+i*32,211,5)
        elif recipe=='disc-lock':
            s=rect(264,207,260,82,BLUE)
            for i in range(6):s+=rect(291+i*32,192,16,113,ORANGE)+path(f'M{291+i*32} {218+(i%3)*12} h16',stroke='#fff',width=8)
            s+=rect(283,309,207,9,DARK)
        else:
            s=rect(275,179,233,139,BLUE)+rect(291,232,202,72,GREY)+path('M291 232 H493',dash='5 4')
            for i in range(5):
                x=312+i*35
                if recipe=='pin-cylinder':s+=rect(x,196,13,35,ORANGE)+rect(x,233,13,28,ORANGE)+coil(x,187,n=1,step=6)
                else:s+=rect(x,210,12,68,ORANGE)+rect(x+2,240,8,12,'#fff')
            s+=rect(271,268,158,12,DARK)
    elif recipe in {'strike','rfid'}:
        if recipe=='strike':s=rect(280,199,123,101)+rect(292,239,182,27,ORANGE)+path('M448 192 H485 V307 H448 v-39 h20 v-38 h-20 Z',BLUE)+circle(480,283,7)+arrow('M504 201 Q550 250 505 298')
        else:s=rect(292,163,140,169,BLUE)+circle(362,218,31,'#fff')+path('M344 222 Q362 188 380 222 M351 224 Q362 208 373 224',stroke=ORANGE)+rect(468,195,57,94,ORANGE)+path('M432 247 H468',dash='6 4')+text(362,290,'READER',12)
    elif recipe in {'hirth','face-teeth'}:
        s=circle(385,245,83,BLUE)+circle(385,245,30,'#fff')
        for a in range(0,360,20):s+=f'<g transform="rotate({a} 385 245)">'+path('M377 168 L385 211 L393 168 Z',ORANGE)+'</g>'
        if recipe=='face-teeth':s+=circle(385,245,57,'none')
        s+=arrow('M494 315 V201')
    elif recipe=='brake':s=circle(385,245,73,BLUE)+rect(285,182,43,122,ORANGE)+rect(442,182,43,122,ORANGE)+arrow('M258 245 H283')+arrow('M512 245 H487')
    elif recipe=='clasp-barrel':
        s=rect(270,214,125,72,ORANGE)+rect(407,214,104,72,BLUE)+circle(263,250,17,BLUE)+circle(530,250,17,BLUE)+path('M388 226 h42 M388 274 h42 M401 226 v48 M409 226 v48 M417 226 v48')+arrow('M361 186 Q405 157 446 186')
    elif recipe=='clasp-box':
        s=rect(250,234,186,33,ORANGE)+rect(400,204,125,93,BLUE)+path('M285 234 H435 l25 -20 v35 h-40',stroke=ORANGE,width=9)+arrow('M458 172 V200')
    elif recipe=='clasp-ring':
        s=path('M403 174 A79 79 0 1 0 459 212',stroke=BLUE,width=20)+path('M404 174 Q452 177 459 212',stroke=ORANGE,width=18)+path('M441 185 l22 -21',stroke=ORANGE,width=8)+arrow('M462 157 Q496 194 473 223')
    elif recipe in {'hook-eye','hook-bolt'}:
        s=rect(265,213,90,68)+path('M304 242 H430 Q476 242 457 275 Q446 291 425 272',stroke=ORANGE,width=13)+circle(447,283,24,BLUE)+circle(447,283,11,'#fff')+arrow('M363 206 Q399 161 447 197')
        if recipe=='hook-bolt':s+=rect(304,229,62,27,ORANGE)
    elif recipe=='gravity':
        s=rect(265,226,40,95)+circle(286,233,10)+path('M286 233 H459 l-12 26 H305 Z',ORANGE)+path('M425 310 V270 H467 V310 Z',BLUE)+arrow('M342 183 V217')
    elif recipe=='hasp':
        s=rect(250,190,55,114)+circle(278,244,9)+rect(281,230,206,31,ORANGE)+path('M447 274 V214 Q459 194 471 214 V274',stroke=BLUE,width=9)+rect(438,276,44,42)+path('M458 297 v11')
    elif recipe=='seal':
        s=circle(330,233,48,BLUE)+circle(330,233,29,'#fff')+circle(437,233,48,BLUE)+circle(437,233,29,'#fff')+rect(321,281,126,26,ORANGE)+path('M335 281 V301 M351 281 V301 M419 281 V301 M435 281 V301')+path('M384 272 l-7 17 14 5 -7 24',stroke='#fff',width=4)
    elif recipe=='tear-tab':
        s=rect(267,214,223,77,BLUE)+path('M287 239 H432 l25 -14 v38 h-25 H287 Z',ORANGE)+rect(325,287,81,24,ORANGE)+path('M325 291 H406',stroke='#fff',width=4,dash='5 4')+arrow('M365 352 V315')
    else:raise AssertionError(f'Recipe has no explicit drawing: {recipe}')
    return s


def locking_diagram(entry):
    recipe=entry['lockingDiagram']
    return ('<defs><marker id="lock-motion" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto"><path d="M0 0 L7 3.5 L0 7 Z" fill="#ff7a1a"/></marker></defs>'
            +text(390,113,'CONCEPTUAL MECHANISM · NOT TO SCALE',11)
            +'<g transform="translate(390 245) scale(.82) translate(-390 -245)">'+mechanism(recipe)+'</g>'
            +text(390,353,entry['lockingFeature'],14)
            +text(390,370,'Orange: retention feature   Blue: mating member',10))

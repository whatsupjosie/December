/* PubCast Foundry: original, deterministic energy-portrait illustration.
 * Presentation only: does not replace the Performer Entity, rig or GLB.
 * The reference is recovery/.../avatar_catalog/pubworld_avatar.png.
 */
(function (root) {
  'use strict';
  const designs={
    MANNY:['swept','beard','#ffd34c'], SHELA:['wave','none','#ff84db'],
    MAN_LARGE:['crest','beard','#7bafff'], MAN_SMALL:['short','none','#59efba'],
    CHILD:['curl','none','#ffe477'], BABY:['baby','none','#e5f6ff'],
    DOG:['dog','none','#ffac68'], GHOST:['ghost','none','#a9dfff'],
    PETE:['wave','none','#ff84db'], REPETE:['short','none','#b4c8f8'],
    PURFLUOUS:['swept','beard','#ffd34c']
  };
  const hex=(s,d)=>/^#[0-9a-f]{6}$/i.test(s||'')?s:d;
  const clamp=(n,a,b)=>Math.min(b,Math.max(a,Number.isFinite(+n)?+n:a));
  const tint=(h,k)=>'#'+[1,3,5].map(i=>Math.round(parseInt(h.slice(i,i+2),16)+(255-parseInt(h.slice(i,i+2),16))*k).toString(16).padStart(2,'0')).join('');
  const dark=(h,k)=>'#'+[1,3,5].map(i=>Math.round(parseInt(h.slice(i,i+2),16)*k).toString(16).padStart(2,'0')).join('');
  let seq=0;
  const head='M113 148 C91 125 94 90 120 64 C146 38 192 41 218 64 C237 81 244 104 235 133 C245 139 247 154 235 168 C230 199 215 222 185 239 C166 250 141 236 124 219 C106 199 100 171 113 148 Z';
  const cheek='M119 145 C135 129 149 136 159 150 M180 151 C195 131 214 137 226 150 M124 174 C139 166 149 166 158 173 M196 174 C211 165 223 170 231 180 M132 190 C145 198 151 205 155 214 M219 191 C209 204 202 210 197 217';
  const ear='M113 132 C87 112 77 136 91 163 C99 178 112 182 118 168 M103 139 C91 131 91 150 105 159';
  const nose='M172 127 C169 146 158 162 165 173 C173 181 190 180 194 173 C198 165 189 159 186 152';
  const hair={
    swept:['M105 139 C72 112 101 61 136 56 C110 54 99 41 103 29 C122 50 151 34 176 38 C164 26 164 19 168 14 C187 34 216 22 235 48 C251 66 245 97 235 122 C224 100 222 81 195 80 C155 66 142 107 105 139 Z',
      'M104 115 C111 75 144 58 183 55 C208 54 229 75 235 99 M105 99 C129 58 161 48 194 49 M112 82 C139 52 165 43 194 43 M129 62 C155 42 179 39 205 46 M152 66 C187 54 215 61 231 84 M182 48 C205 42 226 59 233 76'],
    wave:['M110 163 C73 140 72 89 100 59 C127 25 179 22 218 45 C251 63 260 111 243 146 C237 175 249 208 236 244 C224 229 212 231 206 244 C220 191 237 146 221 104 C201 76 173 82 150 91 C130 111 130 148 110 163 Z',
      'M92 130 C86 88 112 55 151 51 C190 38 225 63 237 103 M98 142 C99 102 107 81 145 67 M110 148 C116 110 126 85 162 76 M163 49 C200 45 231 70 244 111 M235 126 C241 167 224 194 225 227 M246 125 C252 162 241 199 237 230'],
    crest:['M103 137 C86 105 91 73 119 56 L134 31 L151 52 L176 23 L188 47 L213 31 L218 58 C243 77 247 111 234 135 C215 91 139 84 103 137 Z','M109 103 Q130 67 146 56 M143 88 Q159 56 176 39 M178 87 Q192 59 211 47 M210 96 Q225 76 228 85'],
    short:['M106 131 C88 106 94 76 115 60 C151 32 202 41 224 62 C243 78 245 106 234 131 C207 86 147 88 106 131 Z','M103 102 Q126 63 166 62 M127 84 Q161 50 197 62 M164 76 Q203 59 229 94 M111 113 Q136 91 169 91'],
    curl:['M105 133 C81 112 88 77 113 69 C97 45 133 32 147 49 C144 20 189 21 199 47 C226 36 249 65 234 83 C258 111 242 129 231 136 C205 96 146 94 105 133 Z','M109 92 C87 66 132 52 136 79 C136 98 111 98 115 82 M155 70 C139 42 185 31 189 58 C192 75 167 86 164 62 M208 84 C190 63 231 48 235 78'],
    baby:['M129 70 C139 42 160 47 155 64 C146 83 184 83 184 53 C206 71 181 99 150 89 Z','M136 72 Q153 53 152 62 M160 81 Q183 77 184 60']
  };
  const beard='M114 165 C116 198 135 207 156 204 C171 193 184 193 200 204 C215 207 230 190 234 168 C238 216 210 247 186 265 C155 253 111 227 114 165 Z';
  const moustache='M178 190 C160 169 147 201 126 185 C119 180 117 175 118 171 C109 193 137 211 176 195 C209 212 237 199 240 177 C227 198 207 180 192 181 C184 181 181 187 178 190 Z';
  const eyes={
    calm:'M126 140 Q143 126 158 140 Q143 148 126 140 M190 140 Q206 126 221 140 Q205 148 190 140',
    joy:'M126 143 Q143 126 158 143 M190 143 Q206 126 221 143',
    focus:'M126 138 Q143 131 158 140 M190 140 Q205 131 221 138',
    curious:'M126 142 Q143 124 158 142 Q142 153 126 142 M190 140 Q206 130 221 140 Q205 150 190 140'
  };
  const mouths={
    calm:'M155 202 Q177 211 199 202 Q178 217 155 202',
    joy:'M151 199 Q177 213 205 199 Q181 233 151 199 Z',
    focus:'M155 205 Q177 201 199 205',
    curious:'M164 202 Q177 195 189 202 Q177 217 164 202 Z'
  };
  function portrait(options={}) {
    const id=String(options.preset||'MANNY').toUpperCase(), d=designs[id]||designs.MANNY;
    const color=hex(options.color,d[2]), bright=tint(color,.75), mid=tint(color,.32), shade=dark(color,.18);
    const mode=['solid','ghost','energy'].includes(options.mode)?options.mode:'energy';
    const energy=clamp(options.energy??1,0,2), mood=Object.hasOwn(eyes,options.mood)?options.mood:'joy';
    const quality=options.detail==='thumbnail'?0:1;
    const key='pcf'+(++seq), rndSeed=17+id.split('').reduce((a,b)=>a+b.charCodeAt(0),0);
    let seed=rndSeed; const rand=()=>((seed=Math.imul(seed,1664525)+1013904223|0)>>>0)/4294967296;
    const fmt=n=>n.toFixed(2), path=(v,fill='none',stroke=mid,w=1,opacity=1,extra='')=>'<path d="'+v+'" fill="'+fill+'" stroke="'+stroke+'" stroke-width="'+w+'" opacity="'+opacity+'" stroke-linecap="round" stroke-linejoin="round" '+extra+'/>';
    const ring=Array.from({length:quality?48:13},(_,i)=>{
      const a=rand()*Math.PI*2,r=132+(rand()-.5)*14,rx=r+(rand()-.5)*8,ry=r+(rand()-.5)*6;
      return '<ellipse cx="'+fmt(160+(rand()-.5)*6)+'" cy="'+fmt(160+(rand()-.5)*6)+'" rx="'+fmt(rx)+'" ry="'+fmt(ry)+'" transform="rotate('+fmt(a*180/Math.PI)+' 160 160)" fill="none" stroke="'+(i%5?color:bright)+'" stroke-width="'+fmt(.22+rand()*.75)+'" opacity="'+fmt(.08+rand()*.29)+'"/>';
    }).join('');
    function filaments(v,count=14,spread=8){
      let s=path(v,'none',color,4,.22)+'<g fill="none">';
      for(let i=0;i<(quality?count:Math.max(3,count>>2));i++){
        const x=(rand()-.5)*spread,y=(rand()-.5)*spread;
        s+=path(v,'none',i%4===0?bright:mid,.28+rand()*.75,.12+rand()*.55,'transform="translate('+fmt(x)+' '+fmt(y)+')"');
      }
      return s+path(v,'none',bright,1.2,.73)+'</g>';
    }
    let face='';
    if(d[0]==='dog'){
      const dog='M100 151 C76 114 82 70 118 80 L133 108 Q160 91 187 108 L204 80 C238 70 244 114 220 151 C231 190 199 234 160 239 C121 234 89 190 100 151 Z';
      face=path(dog,'url(#'+key+'f)',mid,1.5)+filaments(dog,26,5)+filaments('M110 116 Q91 95 97 134 M210 116 Q229 95 223 134 M123 151 Q134 140 145 151 M175 151 Q186 140 197 151 M122 192 Q142 166 160 184 Q178 166 198 192 M160 186 L160 204 M160 204 Q145 218 135 207 M160 204 Q175 218 185 207',24,5)+path('M149 181 Q160 175 171 181 Q160 195 149 181 Z',bright,mid,1,.86);
    } else if(d[0]==='ghost'){
      const ghost='M160 51 C107 51 91 98 97 150 C102 194 77 222 90 243 C125 224 137 262 160 239 C183 262 195 224 230 243 C243 222 218 194 223 150 C229 98 213 51 160 51 Z';
      face=path(ghost,'url(#'+key+'f)',mid,1)+filaments(ghost,31,6)+filaments('M117 143 Q132 127 147 143 M173 143 Q188 127 203 143 M142 181 Q160 195 178 181 M111 177 Q122 211 107 230 M209 177 Q198 211 213 230',17,6);
    } else {
      const h=hair[d[0]], isBaby=d[0]==='baby', isChild=d[0]==='curl';
      const shape=isBaby?'M104 118 C107 73 139 56 171 61 C211 62 237 90 237 141 C237 205 206 232 171 233 C128 231 98 196 104 118 Z':head;
      face=path(shape,'url(#'+key+'f)',mid,1.4)+filaments(shape,24,5);
      if(!isBaby)face+=filaments(ear,17,5);
      if(h){face+=path(h[0],'url(#'+key+'h)',mid,1.3)+filaments(h[0],30,5)+filaments(h[1],24,9);}
      face+=filaments('M124 125 Q144 111 159 126 M188 126 Q204 111 222 125',14,5);
      face+=filaments(eyes[mood],13,3);
      if(mood==='calm'||mood==='curious')face+=path('M143 135 Q147 140 143 145 M205 135 Q209 140 205 145','none',bright,3,.9);
      face+=filaments(isBaby?'M169 154 Q161 165 174 170 Q185 173 187 165':nose,13,4);
      face+=filaments(cheek,18,isBaby?3:7);
      if(d[1]==='beard'){
        face+=path(beard,'url(#'+key+'h)',mid,1.2)+filaments(beard,23,5);
        face+=filaments('M121 185 Q132 224 181 256 M131 188 Q146 228 185 257 M144 207 Q160 235 185 257 M157 210 Q172 244 185 257 M201 210 Q197 239 186 257 M219 194 Q216 231 186 257',28,8);
        face+=path(moustache,'url(#'+key+'h)',mid,1)+filaments(moustache,22,4)+filaments('M125 185 Q144 199 176 187 M190 187 Q219 200 234 185',18,5);
      }
      face+=filaments(mouths[mood],13,3);
      if(isChild||isBaby)face='<g transform="translate(-6 4)">'+face+'</g>';
    }
    const faint=mode==='ghost'?.68:1, power=mode==='solid'?.27:.32+energy*.28;
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320" width="100%" height="100%" role="img" aria-label="Energy portrait illustration"><defs>'+
      '<radialGradient id="'+key+'b"><stop stop-color="'+dark(color,.27)+'"/><stop offset=".68" stop-color="'+shade+'"/><stop offset="1" stop-color="'+dark(color,.045)+'" stop-opacity=".12"/></radialGradient>'+
      '<radialGradient id="'+key+'f" cx="44%" cy="35%" r="65%"><stop stop-color="'+dark(color,.43)+'" stop-opacity=".7"/><stop offset=".5" stop-color="'+shade+'" stop-opacity=".87"/><stop offset="1" stop-color="'+dark(color,.07)+'" stop-opacity=".83"/></radialGradient>'+
      '<linearGradient id="'+key+'h" x2=".8" y2="1"><stop stop-color="'+dark(color,.39)+'"/><stop offset="1" stop-color="'+dark(color,.09)+'"/></linearGradient>'+
      '<filter id="'+key+'g" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur stdDeviation="'+(quality?5:2)+'"/></filter></defs>'+
      '<circle cx="160" cy="160" r="154" fill="url(#'+key+'b)"/><circle cx="160" cy="160" r="133" fill="none" stroke="'+color+'" stroke-width="9" opacity="'+power+'" filter="url(#'+key+'g)"/>'+
      '<g opacity="'+faint+'">'+ring+'<circle cx="160" cy="160" r="132" fill="none" stroke="'+mid+'" stroke-width="1.2" opacity=".8"/>'+
      '<defs><g id="'+key+'art">'+face+'</g></defs><use href="#'+key+'art" opacity="'+power+'" filter="url(#'+key+'g)"/><use href="#'+key+'art"/></g></svg>';
  }
  function mount(el,options){if(el)el.innerHTML=portrait(options);}
  const api={portrait,mount,designs};
  if(typeof module==='object'&&module.exports)module.exports=api;
  else root.PubCastFilamentArt=api;
})(typeof globalThis!=='undefined'?globalThis:this);

'use strict';
const Bloom = (() => {
  const cols = 100, rows = 68, frames = 240, word = 'соня';
  const palettes = [
    ['180010','7e0039','da0057','ff4e94','ffe9f3'],
    ['1d0711','9d2345','ef566c','ffaba0','fff6e7'],
    ['1c000d','760026','cb003f','ff3264','ffcfca'],
    ['0e0821','5d497c','ad97d3','ebdaf6','fffef4'],
    ['090f30','343296','5756e9','908afc','edeaff'],
    ['1e0016','930042','ee1869','ff88b2','fff1e1'],
    ['001712','00523e','168762','6fcc88','dbffbc'],
    ['481322','be4511','ff962f','ffd464','fff4b5']
  ].map(stops => stops.map(hex => hex.match(/../g).map(s => parseInt(s,16))));
  const clamp = v => Math.max(0, Math.min(1,v));
  const smooth = v => (v=clamp(v), v*v*(3-2*v));
  const surface = (w,h) => {
    const el = document.createElement('canvas');
    el.width=w; el.height=h;
    return el.getContext('2d');
  };
  let seed=48273;
  function random() {
    seed = seed*16807 % 2147483647;
    return seed/2147483647;
  }
  const cells = Array.from({length:cols*rows}, (_,i) => {
    const x=i%cols, y=Math.floor(i/cols);
    return {x:x*10+5,y:y*14+7,char:(x+y*3)%word.length,
      phase:random()*6.283,delay:random()*.32 + (1-x/cols)*.28,
      vx:65+random()*380,vy:random()*360-165,rad:Math.hypot(x-50,y-34)};
  });
  const mono = '"SFMono-Regular",Consolas,"DejaVu Sans Mono",monospace';
  function glyphAtlas() {
    const atlas=surface(word.length*16,8*64*20);
    atlas.textAlign='center'; atlas.font='bold 16px '+mono;
    for (let p=0;p<palettes.length;p++) {
      for (let i=0;i<64;i++) {
        const u=i/63*4, n=Math.min(3,Math.floor(u));
        const color = palettes[p][n].map((v,k) => Math.round(v+(palettes[p][n+1][k]-v)*(u-n)));
        atlas.fillStyle='rgb('+color.join(',')+')';
        for(let j=0;j<word.length;j++) atlas.fillText(word[j],j*16+8,(p*64+i)*20+14,11);
      }
    }
    return atlas.canvas;
  }
  function codePage() {
    const code = [
      'from math import pi, sin, cos',
      'from garden import Flower, Screen',
      '',
      'WORD = "соня"',
      'COLORS = ["#ff6294", "#f7b8dc"]',
      'screen = Screen(background="black")',
      '',
      'def bloom(t, duration):',
      '    u = min(t / duration, 1.0)',
      '    return u * u * (3 - 2 * u)',
      '',
      'def petal(layer, i, u, v, t):',
      '    count = layer.petals',
      '    angle = 2 * pi * i / count',
      '    angle += layer.twist * u',
      '    tilt = bloom(t, 10.5) * pi / 2',
      '    radius = u * sin(tilt)',
      '    x = radius * cos(angle)',
      '    y = radius * sin(angle)',
      '    z = u * cos(tilt) + v ** 2',
      '    return x, y, z',
      '',
      'def light(normal, sun):',
      '    diffuse = max(0, normal @ sun)',
      '    rim = (1 - abs(normal.z)) ** 2',
      '    return 0.1 + 0.7 * diffuse + rim',
      '',
      'def render(flower, time):',
      '    screen.clear()',
      '    for layer in flower.layers:',
      '        for point in layer.surface(time):',
      '            x, y = point.project()',
      '            ink = flower.color(point)',
      '            ch = WORD[(x + y * 3) % 4]',
      '            screen.put(x, y, ch, ink)',
      '    screen.glow(radius=5, strength=0.6)',
      '',
      'def dissolve(letters, dt):',
      '    for p in letters:',
      '        p.x += p.speed * dt',
      '        p.y += sin(p.phase) * dt',
      '        p.fade(1.8)',
      '',
      'def main():',
      '    garden = Flower.collection()',
      '    for flower in garden:',
      '        flower.open()',
      '        while flower.visible:',
      '            render(flower, screen.time)',
      '            screen.update(fps=60)',
      '',
      'if __name__ == "__main__":',
      '    main()',
      ''
    ];
    const line=40, page=surface(900,(code.length+6)*line);
    page.font='24px '+mono;
    for(let n=0;n<code.length+6;n++) {
      const y=n*line+28;
      page.fillStyle='#484b58';page.fillText(String(n%code.length+1).padStart(2),20,y);
      let x=82;
      for (const s of code[n%code.length].match(/"[^"]*"|[a-zA-Z_]+|[0-9.]+|./g)||[]) {
        page.fillStyle=/^(def|from|import|return|while|in|for|if)$/.test(s)?'#ff6296':
          s[0]==='"'?'#afd88d':/^\d/.test(s)?'#e7a36a':
          /^(bloom|light|petal|render|main|dissolve|Flower|Screen|sin|cos|range)$/.test(s)?'#81b6ee':'#c4c7d1';
        page.fillText(s,x,y);
        x+=page.measureText(s).width;
      }
    }
    return {image:page.canvas,period:code.length*line};
  }

  async function create(src) {
    const pic = new Image();
    pic.src=src;
    await pic.decode();
    const temp=surface(pic.width,pic.height);
    temp.drawImage(pic,0,0);
    const pixels=temp.getImageData(0,0,pic.width,pic.height).data;
    const width=pic.width;
    temp.canvas.width=1;
    const letters=glyphAtlas(), page=codePage(), field=surface(1040,1000), halo=surface(260,250);
    function panel(ctx,y,time) {
      ctx.save();ctx.translate(50,y);
      ctx.beginPath();ctx.roundRect(0,0,900,308,28);
      ctx.fillStyle='#0b0c10';ctx.fill();
      ctx.strokeStyle='#1b1d24';ctx.lineWidth=2;ctx.stroke();ctx.clip();
      ['#ff5e59','#febc32','#27c840'].forEach((c,i)=>{
        ctx.beginPath();ctx.arc(36+36*i,47,11,0,2*Math.PI);ctx.fillStyle=c;ctx.fill();
      });
      ctx.textAlign='left';ctx.font='25px '+mono;ctx.fillStyle='#999ca9';
      ctx.fillText('bloom.py — main()',153,56);
      ctx.strokeStyle='#858794';ctx.lineWidth=2.5;
      ctx.beginPath();ctx.moveTo(834,37);ctx.lineTo(854,57);ctx.moveTo(854,37);ctx.lineTo(834,57);ctx.stroke();
      ctx.fillStyle='#08090c';ctx.fillRect(0,94,900,214);
      ctx.fillStyle='#13151c';ctx.fillRect(0,183,900,40);
      const offset=(time*80+4*40)%page.period;
      ctx.drawImage(page.image,0,offset,900,212,0,94,900,212);
      const shade=ctx.createLinearGradient(0,94,0,308);
      shade.addColorStop(0,'#08090ccc');shade.addColorStop(.35,'#08090c15');
      shade.addColorStop(.65,'#08090c15');shade.addColorStop(1,'#08090cdd');
      ctx.fillStyle=shade;ctx.fillRect(0,94,900,214);
      ctx.restore();
    }
    function paint(ctx, time, duration, options={}) {
      const height=1000*ctx.canvas.height/ctx.canvas.width;
      ctx.save();
      ctx.scale(ctx.canvas.width/1000,ctx.canvas.width/1000);
      ctx.fillStyle='#000';ctx.fillRect(0,0,1000,height);
      const part=duration/6;
      const index=Math.min(5,Math.floor(time/part)), local=time/part-index;
      const t=local*14.486;
      // Start moving immediately, then ease into a longer hold at full bloom.
      const u=clamp(t/10.9), progress=u+u*u-u*u*u;
      const frame=index*frames+Math.round((frames-1)*progress);
      const start=4*((frame%40)*cols+Math.floor(frame/40)*rows*width);
      field.clearRect(0,0,1040,1000);
      let i=0;
      for(let y=0;y<rows;y++) {
        let k=start+4*y*width;
        for(let x=0;x<cols;x++,k+=4,i++) {
          const r=pixels[k], g=pixels[k+1], b=pixels[k+2];
          if(r+g+b<6) continue;
          const c=cells[i];
          const entry=smooth((t-.62*c.delay)/.75);
          const exit=smooth((t-12.03-c.delay*1.7)/1.36);
          if(exit>=1 || entry<=0)continue;
          const noise=Math.sin(c.phase+time*2.2);
          const glint=Math.max(0,Math.sin(c.rad*.24-time*1.2+c.phase*.15))**12;
          const light=(r+g+b)/252;
          const angle=.082*x+.065*y-.41*t;
          const shade=.825+.115*Math.cos(angle)+.072*noise+.08*(.5-x/cols);
          const value=Math.min(63,Math.round(63*light**(index===4?1.08:1.42)*shade+glint*5+1));
          const color=g>r && g>b?6:b>r?7:index;
          const alpha=entry*(1-exit);
          field.globalAlpha=alpha;
          const dx=exit*c.vx-(1-entry)*c.vx*.25;
          const dy=(1-alpha)*c.vy*(.4+.5*exit)+exit*25*noise;
          field.drawImage(letters,16*c.char,20*(color*64+value),16,20,
            Math.round(12+c.x+dx+(1.5-c.char)*.55),Math.round(14+c.y+dy),16,20);
        }
      }
      field.globalAlpha=1;
      halo.clearRect(0,0,260,250);
      halo.drawImage(field.canvas,0,0,260,250);
      const bottom=height-(options.footer||0);
      const panelTop=bottom-363;
      const area=options.hideCode?bottom-70:panelTop;
      const center=(area+222)*.5;
      const size=Math.min(1,(area-155)/1000)*(1+.014*Math.sin(t*.74)+.018*u);
      ctx.save();ctx.translate(500,center);ctx.scale(size,size);
      ctx.drawImage(field.canvas,-520,-500);
      ctx.globalCompositeOperation='lighter';
      ctx.globalAlpha=.52;
      ctx.drawImage(halo.canvas,-520,-500,1040,1000);
      ctx.globalAlpha=.21;
      ctx.drawImage(halo.canvas,-525,-505,1050,1010);
      ctx.restore();
      const title='для тебя:'.slice(0,Math.min(9,Math.floor(time*9)+1));
      ctx.textAlign='center';ctx.font='40px '+mono;ctx.fillStyle='#eddce3';
      const ty=Math.min(192,area*.142);
      ctx.fillText(title,500,ty);
      if(time%1.02<.62) {ctx.fillStyle='#f3a9c5';ctx.fillRect(506+ctx.measureText(title).width*.5,ty-36,2.6,43);}
      if(!options.hideCode) panel(ctx,panelTop,time);
      ctx.restore();
    }
    return paint;
  }
  return {create};
})();

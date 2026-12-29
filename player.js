'use strict';
const $ = selector=>document.querySelector(selector);
const canvas=$('canvas'), ctx=canvas.getContext('2d',{alpha:false});
const song=$('audio'), cover=$('#cover'), play=$('#play'), code=$('#code');
const mute=$('#mute'), progress=$('#progress'), notice=$('#notice');
let paint, mode='loading', hiddenCode=false, frameId=0;
const isTelegram=location.hash.includes('tgWebApp') || !!window.Telegram?.WebApp;
if(isTelegram && location.protocol==='https:'){
  const sdk=document.createElement('script');
  sdk.onload=()=>{
    const tg=window.Telegram.WebApp;
    tg.ready(); tg.expand();
    if(tg.isVersionAtLeast('6.9')) tg.setHeaderColor('#000000');
    if(tg.isVersionAtLeast('6.1')) tg.setBackgroundColor('#000000');
  };
  sdk.src='https://telegram.org/js/telegram-web-app.js';
  document.head.append(sdk);
}
function draw() {
  if(!paint || mode!=='playing')return;
  const length=Number.isFinite(song.duration)?song.duration:86.915;
  paint(ctx,song.currentTime,length,{hideCode:hiddenCode,footer:130});
  progress.value=String(Math.round(song.currentTime/length*10000));
  progress.style.setProperty('--pos',progress.value/100+'%');
}
function resize(){
  const box=canvas.getBoundingClientRect();
  if(!box.width)return;
  canvas.width=Math.min(1080,Math.round(box.width*Math.max(2,devicePixelRatio)));
  canvas.height=Math.round(box.height*canvas.width/box.width);
  draw();
}
new ResizeObserver(resize).observe($('main'));
function tick() {
  cancelAnimationFrame(frameId);
  draw();
  if(!song.paused && mode==='playing')frameId=requestAnimationFrame(tick);
}
function show(next){
  mode=next;
  $('#controls').hidden=code.hidden=next!=='playing';
  cover.hidden=next!=='cover';
  canvas.setAttribute('aria-hidden',String(next!=='playing'));
  if(next!=='playing')ctx.clearRect(0,0,canvas.width,canvas.height);
  $('#open').disabled=next!=='cover';
  notice.hidden=true;
  $('#open span').textContent=song.ended?'ещё раз':'открыть';
  tick();
}
function fail(){
  show('loading');
  notice.textContent='Не удалось загрузить открытку. Обновите страницу.';
  notice.hidden=false;
}
async function start() {
  if(song.ended)song.currentTime=0;
  try {
    await song.play();
    show('playing');
  } catch(error) {
    if(song.error)fail();
    else if(mode!=='playing')show('cover');
  }
}
function icon(button, label, path) {
  button.setAttribute('aria-label',label);
  button.querySelector('path').setAttribute('d',path);
}
function toggle(){
  if(song.paused)start();
  else song.pause();
}
song.onplaying=()=>{
  icon(play,'Пауза','M8 5V19M16 5V19');
  show('playing');
};
song.onpause=()=>{
  icon(play,'Продолжить','M6 5L18 12L6 19Z');
  tick();
};
song.onseeked=draw;
song.onended=()=>show('cover');
song.onerror=fail;
$('#open').onclick=start;
play.onclick=toggle;
canvas.onclick=()=>{if(mode==='playing') toggle()};
code.onclick=()=>{
  hiddenCode=!hiddenCode;
  code.classList.toggle('closed',hiddenCode);
  code.setAttribute('aria-label',hiddenCode?'Показать код':'Скрыть код');
  code.querySelector('svg').toggleAttribute('hidden',!hiddenCode);
  draw();
};
mute.onclick=()=>{
  song.muted=!song.muted;
  icon(mute,song.muted?'Включить звук':'Выключить звук',
    'M11 4L5 9H2V15H5L11 20Z'+(song.muted?'M16 9L22 15M22 9L16 15':'M15 8Q19 12 15 16M18 5Q25 12 18 19'));
};
progress.oninput=()=>{
  if(Number.isFinite(song.duration))song.currentTime=song.duration*progress.value/10000;
  draw();
};
document.addEventListener('visibilitychange',()=>{
  if(document.hidden&&!song.paused)song.pause();
});
async function loadTrack() {
  // A local blob also supports scrubbing on hosts without HTTP range requests.
  const url=song.dataset.song;
  if(url.startsWith('data:'))song.src=url;
  else {
    const response=await fetch(url);
    if(!response.ok)throw new Error('audio');
    const data=await response.arrayBuffer();
    song.src=URL.createObjectURL(new Blob([data],{type:'audio/mp4'}));
  }
}
Promise.all([Bloom.create('petals.png'),loadTrack()]).then(([renderer])=>{
  paint=renderer;
  resize();
  if(song.error)return fail();
  show('cover');

}).catch(fail);

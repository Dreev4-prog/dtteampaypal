/* The same reviewed catalogue as the bot. Never translate form values or IDs. */
(() => {
  'use strict';
  let language='ru', catalogue={}, phrases=null;
  const originals=new WeakMap(), attributes=new WeakMap();
  const quote=s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&');
  const ready=fetch('/static/locales/en.json?v=lang1').then(r=>{
    if(!r.ok)throw new Error('Could not load languages');return r.json();
  }).then(data=>{catalogue=data;phrases=new RegExp(Object.keys(data).sort((a,b)=>b.length-a.length).map(quote).join('|'),'gu');});
  function t(value){
    if(language!=='en'||!phrases||typeof value!=='string')return value;
    const saved=[];
    let text=value.replace(/(?:https?:\/\/|tg:\/\/)\S+|@(?!username\b|USERNAME\b)[\p{L}\p{N}_.]+/gu,s=>{saved.push(s);return `\ufff0${saved.length-1}\ufff1`;});
    text=text.replace(phrases,(s,offset,whole)=>{
      const word=c=>c&&/[\p{L}\p{N}_]/u.test(c);
      if(word(s[0])&&word(whole[offset-1])||word(s.at(-1))&&word(whole[offset+s.length]))return s;
      return catalogue[s];
    });
    return text.replace(/\ufff0(\d+)\ufff1/g,(_,i)=>saved[Number(i)]);
  }
  function localize(root=document.body){
    if(!root)return;
    const skip='script,style,code,pre,textarea,input,[data-no-i18n]';
    const walker=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
    while(walker.nextNode()){
      const node=walker.currentNode;
      if(node.parentElement?.closest(skip))continue;
      let prior=originals.get(node);
      if(!prior||node.nodeValue!==prior.rendered)prior={source:node.nodeValue};
      const value=language==='en'?t(prior.source):prior.source;
      if(node.nodeValue!==value)node.nodeValue=value;
      originals.set(node,{source:prior.source,rendered:value});
    }
    const elements=[...(root instanceof Element?[root]:[]),...root.querySelectorAll('[aria-label],[title],[placeholder],[alt]')];
    for(const el of elements){
      if(el.closest('[data-no-i18n]'))continue;
      const map=attributes.get(el)||{};
      for(const key of ['aria-label','title','placeholder','alt']){
        const value=el.getAttribute(key);if(value===null)continue;
        let prior=map[key];if(!prior||value!==prior.rendered)prior={source:value};
        const rendered=language==='en'?t(prior.source):prior.source;
        if(value!==rendered)el.setAttribute(key,rendered);
        map[key]={source:prior.source,rendered};
      }
      attributes.set(el,map);
    }
  }
  const observer=new MutationObserver(()=>{observer.disconnect();localize();observe();});
  const observe=()=>observer.observe(document.body,{subtree:true,childList:true,characterData:true,attributes:true,attributeFilter:['aria-label','title','placeholder','alt']});
  function set(value){
    language=value==='en'?'en':'ru';document.documentElement.lang=language;
    document.getElementById('language-toggle').textContent=language.toUpperCase();
    observer.disconnect();localize();observe();
  }
  window.DTI18n={ready,t,set,localize,get language(){return language;},get locale(){return language==='en'?'en-GB':'ru-RU';}};
  observe();
})();

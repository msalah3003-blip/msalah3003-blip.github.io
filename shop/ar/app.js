(function(){
  var q=document.getElementById("q"),mk=document.getElementById("mk"),cnt=document.getElementById("count"),none=document.getElementById("none");
  var cards=[].slice.call(document.querySelectorAll(".card")),secs=[].slice.call(document.querySelectorAll("[data-sec]")),btns=[].slice.call(document.querySelectorAll(".fbtn"));
  var cat="";
  function run(){
    if(!q)return;
    var t=q.value.trim().toLowerCase(),m=mk.value,n=0,words=t?t.split(/\s+/):[];
    cards.forEach(function(c){
      var hay=c.getAttribute("data-q"),ok=(!cat||c.getAttribute("data-cat")===cat)&&(!m||c.getAttribute("data-maker")===m)&&words.every(function(w){return hay.indexOf(w)>-1});
      c.hidden=!ok;if(ok)n++;
    });
    secs.forEach(function(s){s.hidden=!s.querySelector(".card:not([hidden])")});
    cnt.textContent=n+" / "+cards.length+" "+(cnt.getAttribute("data-label")||"");
    if(none)none.hidden=n>0;
  }
  if(q){
    cnt.setAttribute("data-label",document.documentElement.lang==="ar"?"منتج معروض":"products shown");
    q.addEventListener("input",run);mk.addEventListener("change",run);
    btns.forEach(function(b){b.addEventListener("click",function(){cat=b.getAttribute("data-cat");btns.forEach(function(x){x.classList.toggle("on",x===b)});run()})});
    run();
  }
  [].forEach.call(document.querySelectorAll(".coltog"),function(cb){
    cb.addEventListener("change",function(){
      var col=cb.getAttribute("data-col");
      [].forEach.call(document.querySelectorAll('[data-col="'+col+'"]:not(.coltog)'),function(el){el.hidden=!cb.checked});
    });
  });
})();

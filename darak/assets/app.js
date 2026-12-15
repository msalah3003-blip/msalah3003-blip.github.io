document.addEventListener('DOMContentLoaded',function(){
  var b=document.querySelector('.nav-toggle'),n=document.getElementById('site-nav');
  if(b&&n){b.addEventListener('click',function(){var o=n.classList.toggle('open');
    b.setAttribute('aria-expanded',o?'true':'false');});}

  var f=document.getElementById('search-form');
  if(f){
    var input=document.getElementById('q'),out=document.getElementById('results'),count=document.getElementById('rcount');
    var data=window.SEARCH_INDEX||[];
    function norm(s){return (s||'').toString().toLowerCase()
      .replace(/[\u064B-\u065F\u0670\u06D6-\u06ED]/g,'')
      .replace(/[\u0622\u0623\u0625]/g,'\u0627').replace(/\u0649/g,'\u064A').replace(/\u0629/g,'\u0647');}
    function render(q){
      q=norm(q.trim());
      if(!q){out.innerHTML='<p class="empty">'+(f.getAttribute('data-empty')||'اكتب كلمة للبحث.')+'</p>';
        if(count)count.textContent='';return;}
      var words=q.split(/\s+/).filter(Boolean);
      var hits=data.filter(function(it){
        var h=norm(it.t+' '+(it.s||'')+' '+(it.c||'')+' '+(it.k||''));
        return words.every(function(w){return h.indexOf(w)>-1;});
      }).slice(0,50);
      if(count)count.textContent=hits.length?('نتائج: '+hits.length):'';
      if(!hits.length){out.innerHTML='<p class="empty">لا نتائج مطابقة. جرّب كلمة أقصر أو مختلفة.</p>';return;}
      out.innerHTML=hits.map(function(it){
        return '<div class="result"><h3><a href="'+it.u+'">'+it.t+'</a></h3><p>'+
          (it.c?('<span class="tag">'+it.c+'</span> '):'')+(it.s||'')+'</p></div>';
      }).join('');
    }
    f.addEventListener('submit',function(e){e.preventDefault();render(input.value);
      history.replaceState(null,'',location.pathname+'?q='+encodeURIComponent(input.value));});
    var m=location.search.match(/[?&]q=([^&]*)/);
    if(m){input.value=decodeURIComponent(m[1].replace(/\+/g,' '));}
    render(input.value);
  }

  var qz=document.getElementById('quiz-form');
  if(qz){
    var bank=JSON.parse(document.getElementById('quiz-data').textContent);
    var res=document.getElementById('quiz-result');
    function paint(mark){
      bank.forEach(function(item,i){
        var box=document.getElementById('q'+i);
        box.querySelectorAll('.opt').forEach(function(op,j){
          op.classList.remove('right','wrong');
          var inp=op.querySelector('input');inp.disabled=mark;
          if(mark){
            if(j===item.answer)op.classList.add('right');
            else if(inp.checked)op.classList.add('wrong');
          }
        });
        var why=document.getElementById('why'+i);
        if(why){why.style.display=mark?'block':'none';}
      });
    }
    qz.addEventListener('submit',function(e){
      e.preventDefault();
      var score=0,answered=0;
      bank.forEach(function(item,i){
        var sel=qz.querySelector('input[name="q'+i+'"]:checked');
        if(sel){answered++;if(Number(sel.value)===item.answer)score++;}
      });
      if(answered<bank.length){
        res.innerHTML='أجب عن كل الأسئلة أولًا. أجبت عن '+answered+' من '+bank.length+'.';
        res.style.color='#b45309';return;
      }
      paint(true);
      var pct=Math.round(score/bank.length*100);
      var msg=pct===100?'ممتاز، أتقنت الدرس.':pct>=70?'جيد، راجع الأسئلة التي أخطأت فيها.':'راجع شرح الدرس ثم أعد الاختبار.';
      res.innerHTML='نتيجتك: <span class="score">'+score+' / '+bank.length+'</span> ('+pct+'٪) — '+msg;
      res.style.color='var(--ink)';
      document.getElementById('quiz-again').style.display='inline-flex';
    });
    var again=document.getElementById('quiz-again');
    if(again){again.addEventListener('click',function(){
      qz.reset();paint(false);res.innerHTML='';again.style.display='none';
      window.scrollTo({top:document.getElementById('quiz').offsetTop-80,behavior:'smooth'});
    });}
    paint(false);
  }
});
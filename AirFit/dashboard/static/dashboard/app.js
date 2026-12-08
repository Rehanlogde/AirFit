const $ = id => document.getElementById(id);
const escapeHTML = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let forecastSequence = 0, historySequence = 0;
const charts = new Map();
async function getJSON(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 20000);
  try {
    const response = await fetch(url, {signal: controller.signal, cache: 'no-store'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Request failed. Please retry.');
    return data;
  } catch (error) {
    if (error.name === 'AbortError') throw new Error('The request timed out. Please retry.');
    throw error;
  } finally { clearTimeout(timer); }
}
function chart(id, points, series, tooltip) {
  charts.set(id, {points, series, tooltip});
  const w=Math.max(300,$(id).clientWidth),h=260,left=40,right=18,top=18,bottom=42;
  const max=Math.max(100,Math.ceil(Math.max(...points.flatMap(p=>series.map(s=>p[s.key])))/50)*50);
  const x=i=>left+i*(w-left-right)/Math.max(1,points.length-1), y=v=>h-bottom-v/max*(h-top-bottom);
  let svg=`<svg viewBox="0 0 ${w} ${h}" role="group" aria-label="Daily AQI chart; focus points for values">`;
  for(let i=0;i<=4;i++){const value=max*i/4;svg+=`<line x1="${left}" y1="${y(value)}" x2="${w-right}" y2="${y(value)}" stroke="#e9ebe1"/><text x="5" y="${y(value)+4}">${Math.round(value)}</text>`;}
  if(id==='history-chart' && max>200)svg+=`<line x1="${left}" y1="${y(200)}" x2="${w-right}" y2="${y(200)}" stroke="#dc9366" stroke-dasharray="5 5"/><text x="${w-right-5}" y="${y(200)-6}" text-anchor="end">HIGH AQI · 200</text>`;
  for(const s of series) svg+=`<polyline fill="none" stroke="${s.color}" stroke-width="2.5" points="${points.map((p,i)=>`${x(i)},${y(p[s.key])}`).join(' ')}"/>`;
  points.forEach((p,i)=>{const label=`${p.date}: ${series.map(s=>`${s.label} ${p[s.key]}`).join(', ')}`;svg+=`<circle tabindex="0" cx="${x(i)}" cy="${y(p[series[0].key])}" r="3.5" data-label="${escapeHTML(label)}" aria-label="${escapeHTML(label)}"><title>${escapeHTML(label)}</title></circle>`;});
  for(const i of [...new Set([0,Math.floor((points.length-1)/2),points.length-1])])svg+=`<text x="${x(i)}" y="${h-12}" text-anchor="${i===0?'start':i===points.length-1?'end':'middle'}">${points[i].date}</text>`;
  svg+='</svg>';
  $(id).innerHTML=svg;
  $(id).querySelectorAll('circle').forEach(dot=>['focus','mouseenter','click'].forEach(event=>dot.addEventListener(event,()=>{$(tooltip).textContent=dot.dataset.label;$(id).querySelectorAll('circle').forEach(c=>c.classList.toggle('active',c===dot));})));
  $(id).querySelector('svg').addEventListener('pointermove',event=>{if(event.pointerType==='touch')return;const box=event.currentTarget.getBoundingClientRect();const index=Math.max(0,Math.min(points.length-1,Math.round(((event.clientX-box.left)/box.width*w-left)/(w-left-right)*(points.length-1))));const dots=$(id).querySelectorAll('circle');if(dots[index]){$(tooltip).textContent=dots[index].dataset.label;dots.forEach((c,i)=>c.classList.toggle('active',i===index));}});
}
async function loadHistory(days=30){
  const sequence=++historySequence;
  $('history-status').textContent='Loading observations…';
  try{
    const data=await getJSON(`/api/history/?days=${days}`);
    if(sequence!==historySequence)return;
    $('location').textContent=data.location.toUpperCase();
    chart('history-chart',data.points,[{key:'aqi',label:'AQI',color:'#b99d0b'}],'history-tooltip');
    const s=data.stats;
    $('stats').innerHTML=[['Mean AQI',s.mean],['Minimum',s.minimum],['Maximum',s.maximum],['Std. deviation',s.standard_deviation],['High-pollution days',`${s.high_days} / ${s.count}`]].map(([label,value])=>`<div class="stat"><span>${label}</span><strong>${value}</strong></div>`).join('');
    $('history-status').textContent='';
  }catch(error){if(sequence!==historySequence)return;$('history-status').innerHTML=`<span class="error">${escapeHTML(error.message)}</span> <button id="history-retry">Retry history</button>`;$('history-retry').onclick=()=>loadHistory(days);}
}
async function loadForecast(){
  const sequence=++forecastSequence;
  $('forecast-result').hidden=true;
  $('forecast-status').innerHTML='<span class="spinner" aria-hidden="true"></span>Fetching AQI prediction…';
  $('activity').textContent='Waiting for the forecast…';
  $('performance').textContent='Calculating held-out metrics…';
  $('comparison-chart').innerHTML='';
  try{
    const d=await getJSON(`/api/forecast/?profile=${encodeURIComponent($('profile').value)}`);
    if(sequence!==forecastSequence)return;
    $('forecast-status').textContent='';
    $('forecast-result').innerHTML=`<div class="forecast-grid"><div><div class="aqi">${d.aqi}</div><span class="badge">${escapeHTML(d.category)}</span></div><div class="forecast-detail"><b>Forecast for ${d.forecast_date}</b><p>Estimated 90% range <b>${d.range[0]}–${d.range[1]} AQI</b><br>Last input observation: ${d.last_observation} (daily, India)</p><small>Ridge regression · category from rounded predicted AQI</small></div></div>${d.stale?'<p class="uncertainty">Stale data: this forecast is for an earlier date, not today. Run the regeneration command to refresh.</p>':''}`;
    $('forecast-result').hidden=false;
    loadPredictionLog();
    const a=d.advice;
    $('activity').innerHTML=`<p><b>High pollution: ${d.high_pollution}</b> <span class="badge">${d.probability}% estimated probability</span></p><p class="footnote">Logistic classifier for next-day observed AQI &gt; 200; Yes at probability ≥ 50%. This is separate from the regression AQI category.</p><p><b>Optional short walk: ${a.optional_short_walk}</b> · ${escapeHTML(a.profile)} profile</p><p class="${d.uncertain?'uncertainty':'footnote'}">${d.uncertain?'The prediction range crosses an AQI advisory band. ':''}Activity guidance uses the rounded upper range bound: <b>${d.guidance_aqi} AQI (${escapeHTML(a.category)})</b>, as a conservative project policy.</p><div class="advice-grid"><article><h3>↗ Short walk</h3>${escapeHTML(a.walking_guidance)}</article><article><h3>↗ Outdoor workout</h3>${escapeHTML(a.workout_guidance)}</article><article><h3>↗ Essential trips</h3>${escapeHTML(a.mask_guidance)}</article></div><p class="footnote">The Yes/No walk output is a project recommendation for a short optional walk. It is not a personalized medical clearance.</p>`;
    $('activity').innerHTML=`<div class="decision-row"><div class="decision-main"><span class="decision-label">Optional short walk</span><strong class="decision-answer">${escapeHTML(a.optional_short_walk)}</strong><span>${escapeHTML(a.walking_guidance)}</span></div><div class="decision-risk"><span class="decision-label">High pollution · AQI &gt; 200</span><strong>${escapeHTML(d.high_pollution)}</strong><span>${d.probability}% model probability</span></div></div><p class="guidance-note ${d.uncertain?'uncertainty':''}">${d.uncertain?'The estimated range crosses an AQI band. ':''}Guidance uses the upper range value, <b>${d.guidance_aqi} AQI</b> (${escapeHTML(a.category)}).</p><details class="advice-more"><summary>Workout and essential-trip guidance <span aria-hidden="true">↗</span></summary><div class="advice-grid"><article><h3>Outdoor workout</h3>${escapeHTML(a.workout_guidance)}</article><article><h3>Essential trips</h3>${escapeHTML(a.mask_guidance)}</article></div><p class="footnote">Short-walk Yes/No is a project recommendation, not medical clearance. Sensitive includes people at greater risk from pollution.</p></details>`;
    const m=d.metrics;
    $('performance').innerHTML=`<div class="metrics">${[['Ridge MAE',m.mae],['Ridge RMSE',m.rmse],['Test range coverage',m.coverage+'%'],['Missed high days',m.missed_high_days]].map(([l,v])=>`<div class="stat"><span>${l}</span><strong>${v}</strong></div>`).join('')}</div><div class="table-wrap"><table><thead><tr><th>Evaluation</th><th>Ridge / classifier</th><th>Persistence</th></tr></thead><tbody><tr><td>MAE / RMSE</td><td>${m.mae} / ${m.rmse}</td><td>${m.baseline_mae} / ${m.baseline_rmse}</td></tr><tr><td>Precision / Recall</td><td>${m.precision}% / ${m.recall}%</td><td>—</td></tr></tbody></table><table aria-label="Confusion matrix"><caption>Confusion matrix · rows = actual; columns = predicted</caption><thead><tr><th></th><th>Predicted No</th><th>Predicted Yes</th></tr></thead><tbody><tr><th>Actual No</th><td>${m.confusion_matrix[0][0]}</td><td>${m.confusion_matrix[0][1]}</td></tr><tr><th>Actual Yes</th><td>${m.confusion_matrix[1][0]} missed</td><td>${m.confusion_matrix[1][1]}</td></tr></tbody></table></div><p class="footnote">Chronological target-date splits: training ${m.train_count} (${m.train_dates.join(' to ')}); calibration ${m.calibration_count} (${m.calibration_dates.join(' to ')}); test ${m.test_count} (${m.test_dates.join(' to ')}). Preprocessing fitted on training only.</p><p class="footnote">● Observed (gold) &nbsp; ● Ridge (green) &nbsp; ● Persistence (gray)</p>`;
    [...$('performance').children].slice(1).forEach(element=>$('comparison-chart').before(element));
    chart('comparison-chart',d.comparison,[{key:'observed',label:'Observed',color:'#b99d0b'},{key:'predicted',label:'Ridge',color:'#397967'},{key:'baseline',label:'Persistence',color:'#aeb3aa'}],'comparison-tooltip');
  }catch(error){if(sequence!==forecastSequence)return;$('forecast-status').innerHTML=`<div class="error">${escapeHTML(error.message)} <button id="retry">Retry</button></div>`;$('retry').onclick=loadForecast;$('activity').textContent='Activity guidance is unavailable until a forecast succeeds.';$('performance').textContent='Model evaluation unavailable.';}
}
async function loadPredictionLog(){
  try{
    const data=await getJSON('/api/prediction-log/');
    $('prediction-log').innerHTML=data.predictions.length?`<div class="table-wrap"><table><thead><tr><th>Recorded (IST)</th><th>Forecast date</th><th>Profile</th><th>AQI</th><th>Range</th><th>High pollution</th></tr></thead><tbody>${data.predictions.map(p=>`<tr><td>${escapeHTML(p.logged_at_ist.replace('T',' '))}</td><td>${escapeHTML(p.forecast_date)}</td><td>${escapeHTML(p.profile)}</td><td><b>${escapeHTML(p.predicted_aqi)}</b> · ${escapeHTML(p.category)}</td><td>${escapeHTML(p.range_low)}–${escapeHTML(p.range_high)}</td><td>${escapeHTML(p.high_pollution)} (${escapeHTML(p.high_pollution_probability_percent)}%)</td></tr>`).join('')}</tbody></table></div>`:'No predictions recorded yet.';
  }catch(error){$('prediction-log').textContent=`Could not read the log: ${error.message}`;}
}
document.querySelectorAll('[data-days]').forEach(button=>button.addEventListener('click',()=>{document.querySelectorAll('[data-days]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));loadHistory(Number(button.dataset.days));}));
$('profile').addEventListener('change',loadForecast);
document.querySelector('.deep-dive').addEventListener('toggle',()=>{const c=charts.get('comparison-chart');if(c&&document.querySelector('.deep-dive').open)chart('comparison-chart',c.points,c.series,c.tooltip);});
window.addEventListener('resize',()=>charts.forEach((c,id)=>{if($(id).querySelector('svg'))chart(id,c.points,c.series,c.tooltip);}));
loadHistory();loadForecast();loadPredictionLog();

'use strict';
const api='/api/mvp/v1/file-risk';
const el=id=>document.getElementById(id);
let bundles=[], current=[], selected=null;
const node=(tag,value,cls)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=value;if(cls)n.className=cls;return n;};
const fmt=v=>v===null||v===undefined?'Unavailable':Number(v).toLocaleString(undefined,{maximumFractionDigits:2});
async function get(path){const r=await fetch(api+path);const data=await r.json();if(!r.ok)throw Error(data.error||'Evidence unavailable');return data;}
function setOptions(select,values,empty){select.replaceChildren();if(empty){const option=node('option',empty);option.value='';select.append(option);}for(const value of values)select.append(Object.assign(node('option',value),{value}));}
function query(){const params=new URLSearchParams();for(const id of ['repository','language','priority'])if(el(id).value)params.set(id,el(id).value);params.set('sort',el('sort').value);params.set('order','desc');return '?'+params.toString();}
function renderRows(){const body=el('files');body.replaceChildren();if(!current.length){body.append(node('tr','No files match the selected evidence filters.'));return;}for(const file of current){const tr=node('tr');tr.tabIndex=0;tr.setAttribute('aria-label',`Inspect ${file.path}`);tr.addEventListener('click',()=>show(file));tr.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' ')show(file);});const debt=file.sonar.maintainability_debt_minutes;const priority=node('span',file.priority.level,`priority priority-${file.priority.level.toLowerCase()}`);tr.append(node('td',file.path),node('td',file.language),node('td',debt.status==='OBSERVED'?`${fmt(debt.value)} min`:debt.status),node('td',''),node('td',file.git.status==='OBSERVED'?String(file.git.commits_90d):'Unavailable'));tr.children[3].replaceChildren(priority);body.append(tr);}}
function block(title,content){const section=node('section','');section.append(node('h3',title));if(typeof content==='string')section.append(node('p',content));else section.append(content);return section;}
function showActionable(evidence){
    const list=node('ul','');
    for(const finding of evidence.findings||[]){
        list.append(node('li',`Line ${finding.start} · ${finding.category} · ${finding.justification} ${finding.remediation}`));
    }
    for(const comment of evidence.acknowledgments||[]){
        if(comment.review_status==='CANDIDATE')list.append(node('li',`Lines ${comment.start_line}–${comment.end_line} · Debt acknowledgment · ${comment.text}`));
    }
    return block('Source review evidence',list.childNodes.length?list:`${evidence.status} · ${evidence.reason||'No actionable candidate found.'}`);
}
function show(file){selected=file;const d=el('details');d.replaceChildren(node('h2',`Selected: ${file.path}`),node('p',`${file.language} · repository ${file.repository_id} · revision ${file.revision}`));const metrics=node('div','metrics');const debt=file.sonar.maintainability_debt_minutes;metrics.append(metric('Measured maintainability debt',debt.status==='OBSERVED'?`${fmt(debt.value)} min`:debt.status),metric('Commits, last 90 days',file.git.status==='OBSERVED'?fmt(file.git.commits_90d):'Unavailable'),metric('Lines changed, last 90 days',file.git.status==='OBSERVED'?fmt(file.git.lines_added_90d+file.git.lines_removed_90d):'Unavailable'),metric('Suggested priority',file.priority.level));d.append(metrics);if(file.actionable)d.append(showActionable(file.actionable));const issues=node('ul','');for(const issue of file.sonar.issues||[])issues.append(node('li',`${issue.severity||'Unknown'} · ${issue.type||'Issue'} · ${issue.message||issue.rule||'No message'}`));d.append(block('SonarQube issues',issues.childNodes.length?issues:'No file-level issues were supplied.'));d.append(block('SonarQube measures',JSON.stringify(file.sonar.metrics)));const gitHistory=(file.git.recent_commits||[]).map(commit=>`${commit.revision.slice(0,12)} · ${commit.author} · +${commit.added}/-${commit.removed}`).join('\n');d.append(block('Git activity',gitHistory||'No recent Git commits were observed.'));const ai=file.ai;const aiText=ai.status==='OBSERVED'?(ai.labels.length?ai.labels.map(label=>label+' debt').join(', '):'No category crossed the configured threshold.'):`${ai.status}: ${ai.reason||'No inference was run.'}`;d.append(block('Experimental AI warnings (not used for priority)',aiText));d.append(block('Why this priority?',file.priority.reason));d.append(block('Evidence and provenance',`Sonar: ${file.sonar.maintainability_debt_minutes.status} · ${JSON.stringify(file.sonar.source)}. Git: ${file.git.status}; rename handling ${file.git.rename_status||'not available'}. AI: ${ai.status}. Cutoff: ${file.evidence.cutoff_utc}.`));if(ai.status==='OBSERVED'){const scores=node('ul','');for(const [label,score] of Object.entries(ai.scores||{}))scores.append(node('li',`${label}: ${Number(score).toFixed(3)}`));d.append(block('Experimental model scores',scores));const methods=node('ul','');for(const method of ai.methods||[])methods.append(node('li',`${method.name} · lines ${method.start_line}-${method.end_line} · ${method.predicted_labels.join(', ')||'no labels'} · input ${method.input_sha256.slice(0,12)}`));d.append(block('Method source locations',methods));}}
function metric(label,value){const a=node('article','metric');a.append(node('p',label),node('strong',value));return a;}
async function refresh(){const identity=el('bundle').value;if(!identity)return;el('status').textContent='Verifying file evidence…';const rows=await get(`/bundles/${encodeURIComponent(identity)}/files${query()}`);if(el('bundle').value!==identity)return;current=rows;renderRows();el('status').textContent=`${current.length} file(s) · verified source evidence · priority heuristic ${bundles.find(b=>b.bundle_id===identity).heuristic}`;}
async function changeBundle(){
    selected=null;
    current=[];
    el('details').replaceChildren(node('h2','File details'),node('p','Select a file to inspect its evidence.'));
    renderRows();
    setOptions(el('repository'),[],'All repositories');
    setOptions(el('language'),[],'All languages');
    const identity=el('bundle').value;
    if(!identity)return;
    const files=await get(`/bundles/${encodeURIComponent(identity)}/files`);
    if(el('bundle').value!==identity)return;
    setOptions(el('repository'),[...new Set(files.map(f=>f.repository_id))],'All repositories');
    setOptions(el('language'),[...new Set(files.map(f=>f.language))],'All languages');
    await refresh();
}
async function start(){bundles=await get('/bundles');setOptions(el('bundle'),bundles.map(b=>b.bundle_id));if(!bundles.length){el('status').textContent='No complete file-risk bundles are available.';return;}await changeBundle();}
el('bundle').addEventListener('change',()=>changeBundle().catch(e=>el('status').textContent=e.message));
for(const id of ['repository','language','priority','sort'])el(id).addEventListener('change',()=>refresh().catch(e=>el('status').textContent=e.message));
start().catch(e=>el('status').textContent=e.message);

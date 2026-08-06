import { FormEvent, useEffect, useRef, useState } from 'react'
import { Clipboard, Download, FileText, LoaderCircle, LockKeyhole, LogOut, Paperclip, Plus, Send, ShieldCheck, Trash2, Upload, UserRound } from 'lucide-react'

type Conversation={conversation_id:number,title:string,status:string}
type Msg={role:string,parts:{type:string,text?:string}[]}
type Metric={metric_name:string,metric_value:string|number,metric_unit:string,metric_period:string}
type Evidence={source_type:string,source_name:string,evidence_text:string,related_metric:string,confidence:number}
type AnalysisResult={task_id:string,problem_definition:string,key_metrics:Metric[],evidence_list:Evidence[],conclusion_text:string,missing_data_text:string,next_action_text:string[]}
type Attachment={attachment_id:string,raw_name:string,path:string,mime_type:string,size:number,parse_status:string,created_at?:string}
type CurrentUser={id:number,external_user_id:string,username:string,display_name:string,role:string}
type LoginResult={user:{sub:string,username:string,display_name:string,role:string},expires_in:number}

const statusText:Record<string,string>={
  '就绪':'就绪','连接中':'正在连接','ack':'任务已创建','message_start':'分析开始',
  'message_delta':'正在分析','tool_start':'正在查询数据','tool_finish':'数据查询完成',
  'task_status':'正在归因','result_ready':'结果已生成','done':'分析完成','error':'分析失败'
}

async function api<T>(path:string,init?:RequestInit):Promise<T>{const r=await fetch(path,{credentials:'same-origin',headers:{'Content-Type':'application/json',...(init?.headers||{})},...init});if(!r.ok){let payload:{message?:string;detail?:string}={};try{payload=await r.json()}catch{/* empty response */}throw new Error(payload.message||payload.detail||r.statusText)}return r.json()}
const formatSize=(size:number)=>size<1024?`${size} B`:size<1024*1024?`${(size/1024).toFixed(1)} KB`:`${(size/1024/1024).toFixed(1)} MB`
const formatTime=(value?:string)=>value?new Date(value).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit'}):'刚刚'

export default function App(){
  const [authReady,setAuthReady]=useState(false),[user,setUser]=useState<CurrentUser>(),[loginError,setLoginError]=useState(''),[loginBusy,setLoginBusy]=useState(false)
  const [username,setUsername]=useState(''),[password,setPassword]=useState('')
  const [items,setItems]=useState<Conversation[]>([]),[current,setCurrent]=useState<number>(),[messages,setMessages]=useState<Msg[]>([])
  const [input,setInput]=useState(''),[status,setStatus]=useState('就绪'),[result,setResult]=useState<AnalysisResult>()
  const [attachments,setAttachments]=useState<Attachment[]>([]),[uploadProgress,setUploadProgress]=useState<number>(),[uploadError,setUploadError]=useState('')
  const fileInput=useRef<HTMLInputElement>(null)
  const load=()=>api<Conversation[]>('/api/chat/ls').then(setItems)
  const loadAttachments=(conversationId:number)=>api<Attachment[]>(`/api/chat/attachments?conversation_id=${conversationId}`).then(setAttachments)
  useEffect(()=>{api<CurrentUser>('/api/auth/me').then(setUser).catch(()=>setUser(undefined)).finally(()=>setAuthReady(true))},[])
  useEffect(()=>{if(user)load()},[user])
  useEffect(()=>{if(user&&current){api<Msg[]>(`/api/chat/ls/${current}`).then(setMessages);loadAttachments(current)}else{setAttachments([])}},[current,user])
  async function login(e:FormEvent){e.preventDefault();setLoginBusy(true);setLoginError('');try{await api<LoginResult>('/auth-api/api/login',{method:'POST',body:JSON.stringify({username:username.trim(),password})});const me=await api<CurrentUser>('/api/auth/me');setUser(me);setPassword('')}catch(error){setLoginError(error instanceof Error?error.message:'登录失败，请稍后重试')}finally{setLoginBusy(false)}}
  async function logout(){try{await api('/auth-api/api/logout',{method:'POST'})}finally{setUser(undefined);setItems([]);setCurrent(undefined);setMessages([]);setAttachments([]);setResult(undefined);setStatus('就绪')}}
  async function create(){const c=await api<Conversation>('/api/chat/create',{method:'POST',body:JSON.stringify({title:'新对话',is_draft:true})});setItems([c,...items]);setCurrent(c.conversation_id)}
  async function remove(id:number){await api('/api/chat/delete',{method:'POST',body:JSON.stringify({conversation_ids:[id]})});if(current===id){setCurrent(undefined);setMessages([])}load()}
  function uploadFile(file?:File){if(!file||!current)return;setUploadError('');setUploadProgress(0);const body=new FormData();body.append('conversation_id',String(current));body.append('file',file);const xhr=new XMLHttpRequest();xhr.open('POST','/api/chat/attachment/upload');xhr.upload.onprogress=e=>{if(e.lengthComputable)setUploadProgress(Math.round(e.loaded/e.total*100))};xhr.onload=()=>{setUploadProgress(undefined);if(xhr.status>=200&&xhr.status<300){loadAttachments(current);if(fileInput.current)fileInput.current.value=''}else{try{setUploadError(JSON.parse(xhr.responseText).message||'上传失败')}catch{setUploadError('上传失败')}}};xhr.onerror=()=>{setUploadProgress(undefined);setUploadError('网络错误，上传失败')};xhr.send(body)}
  async function deleteFile(item:Attachment){if(!confirm(`确定删除附件“${item.raw_name}”吗？`))return;await api(`/api/chat/attachment/delete?attachment_id=${encodeURIComponent(item.attachment_id)}`,{method:'POST'});if(current)loadAttachments(current)}
  async function send(e:FormEvent){e.preventDefault();if(!current||!input.trim())return;const text=input;setInput('');setMessages([...messages,{role:'user',parts:[{type:'text',text}]}]);setStatus('连接中')
    const t=await api<{websocket_token:string}>('/api/chat/ws-token',{method:'POST'});const proto=location.protocol==='https:'?'wss':'ws';const ws=new WebSocket(`${proto}://${location.host}/api/chat/ws/chat?conversation_id=${current}&websocket_token=${encodeURIComponent(t.websocket_token)}`)
    ws.onopen=()=>ws.send(JSON.stringify({type:'analyze',request_id:crypto.randomUUID(),message:{role:'user',parts:[{type:'text',text}]}}))
    ws.onmessage=async ev=>{const x=JSON.parse(ev.data);setStatus(x.type);if(x.type==='result_ready'){const r=await api<AnalysisResult>(`/api/results/${x.task_id}`);setResult(r);setMessages(m=>[...m,{role:'assistant',parts:[{type:'text',text:r.conclusion_text}]}])}if(x.type==='done')ws.close()}
  }
  if(!authReady)return <main className="auth-screen"><div className="auth-loading"><LoaderCircle/><span>正在确认登录状态</span></div></main>
  if(!user)return <main className="auth-screen"><section className="login-card"><div className="login-brand"><span><ShieldCheck/></span><div><b>Insight Agent</b><small>经营归因分析工作台</small></div></div><div className="login-heading"><h1>欢迎回来</h1><p>登录后访问你的会话、数据附件与分析结果</p></div><form className="login-form" onSubmit={login}><label><span>用户名</span><div><UserRound size={17}/><input autoFocus autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} placeholder="请输入用户名"/></div></label><label><span>密码</span><div><LockKeyhole size={17}/><input type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} placeholder="请输入密码"/></div></label>{loginError&&<p className="login-error">{loginError}</p>}<button disabled={loginBusy||!username.trim()||!password}>{loginBusy?<><LoaderCircle className="spin" size={17}/>正在登录</>:<>登录工作台</>}</button></form><footer><LockKeyhole size={12}/>身份信息仅通过安全会话 Cookie 保存</footer></section></main>
  return <main className="shell"><aside className="sidebar"><h1>Insight Agent</h1><button className="new" onClick={create}><Plus size={17}/>新建对话</button><nav className="conv-list">{items.map(x=><div className={'conv '+(current===x.conversation_id?'active':'')} key={x.conversation_id}><button onClick={()=>setCurrent(x.conversation_id)}>{x.title}</button><Trash2 size={15} onClick={()=>remove(x.conversation_id)}/></div>)}</nav><section className="attachment-panel"><div className="attachment-title"><span><Paperclip size={15}/>会话附件</span><button disabled={!current||uploadProgress!==undefined} onClick={()=>fileInput.current?.click()} title="上传附件"><Upload size={15}/></button></div><input ref={fileInput} type="file" hidden accept=".csv,.xlsx,.xls,.json,.txt,.md,.pdf,.docx" onChange={e=>uploadFile(e.target.files?.[0])}/>{uploadProgress!==undefined&&<div className="uploading"><div><span style={{width:`${uploadProgress}%`}}/></div><small>正在上传 {uploadProgress}%</small></div>}{uploadError&&<p className="upload-error">{uploadError}</p>}{!current?<p className="attachment-empty">选择会话后可上传资料</p>:attachments.length===0?<p className="attachment-empty">暂无附件，支持 CSV、Excel、PDF 等</p>:<div className="attachment-list">{attachments.map(item=><article className="attachment-item" key={item.attachment_id}><FileText size={16}/><div><b title={item.raw_name}>{item.raw_name}</b><span>{formatSize(item.size)} · {formatTime(item.created_at)}</span><small className={'parse '+item.parse_status}>{item.parse_status==='success'?'解析完成':item.parse_status}</small></div><a href={`/api/chat/attachment/get?attachment_id=${encodeURIComponent(item.attachment_id)}`} title="下载"><Download size={14}/></a><button onClick={()=>deleteFile(item)} title="删除"><Trash2 size={14}/></button></article>)}</div>}</section><section className="user-panel"><span className="user-avatar">{user.display_name.slice(0,1).toUpperCase()}</span><div><b>{user.display_name}</b><small>{user.role==='system_admin'?'系统管理员':'业务分析员'}</small></div><button onClick={logout} title="退出登录"><LogOut size={15}/></button></section></aside>
    <section className="chat"><header><b>{items.find(x=>x.conversation_id===current)?.title||'请选择会话'}</b><span className={'status '+status}>{statusText[status]||status}</span></header><div className="stream">{messages.map((m,i)=><article key={i} className={m.role}>{m.parts.map((p,j)=><p key={j}>{p.text}</p>)}</article>)}</div><form onSubmit={send}><textarea value={input} onChange={e=>setInput(e.target.value)} placeholder="输入经营分析问题，例如：7月搜索曝光增长但转化下降，哪些商品应优先优化？"/><button disabled={!current}><Send/></button></form></section>
    <aside className="result"><h2><FileText size={20}/>经营归因结果</h2>{result?<div className="result-content">
      <section><h3>问题定义</h3><p>{result.problem_definition}</p></section>
      <section><h3>关键指标</h3><div className="metric-grid">{result.key_metrics.map((m,i)=><div className="metric" key={i}><small>{m.metric_name}</small><strong>{m.metric_value}<em>{m.metric_unit}</em></strong><span>{m.metric_period}</span></div>)}</div></section>
      <section><h3>核心证据</h3>{result.evidence_list.map((e,i)=><div className="evidence" key={i}><div><b>{e.source_name}</b><span>{Math.round(e.confidence*100)}% 置信度</span></div><p>{e.evidence_text}</p><small>关联指标：{e.related_metric}</small></div>)}</section>
      <section className="conclusion"><h3>归因结论 <button title="复制结论" onClick={()=>navigator.clipboard.writeText(result.conclusion_text)}><Clipboard size={14}/></button></h3><p>{result.conclusion_text}</p></section>
      <section><h3>待补充数据</h3><p>{result.missing_data_text}</p></section>
      <section><h3>下一步建议</h3><ol>{result.next_action_text.map((x,i)=><li key={i}>{x}</li>)}</ol></section>
      <a className="download" href={`/api/results/${result.task_id}/download?format=html`}>导出完整 HTML 报告</a>
    </div>:<p className="muted">分析完成后，这里将展示指标、证据、结论与行动建议。</p>}</aside></main>
}

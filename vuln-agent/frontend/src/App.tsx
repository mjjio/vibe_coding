import { Component, useEffect, useMemo, useState, type ComponentType, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import ReactEChartsCoreModule from "echarts-for-react/lib/core";
import * as echarts from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import {
  Activity, AlertTriangle, ArrowLeft, Boxes, CheckCircle2, ChevronRight,
  CircleDot, FileCode2, FileText, LogOut, Network, Play, Plus, Radar,
  Settings, ShieldCheck, Square, Terminal, Trash2, UserRound, X
} from "lucide-react";
import { api, type Project, type User } from "./api";
import { useUIStore } from "./store";

type RecordData = Record<string, any>;
type Tab = "overview" | "workers" | "vulnerabilities" | "paths" | "report" | "logs";
const stageNames: Record<string, string> = {
  environment_scan: "环境识别", code_analysis: "代码分析", vulnerability_verify: "漏洞验证",
  report_generate: "报告生成", done: "已完成"
};
const statusNames: Record<string, string> = {
  idle: "等待中", running: "运行中", success: "已完成", completed: "已完成",
  failed: "失败", stopped: "已停止", created: "待启动", pending: "待验证", confirmed: "已确认",
  active: "正常", disabled: "已停用"
};
echarts.use([LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);
const ReactEChartsCore = (((ReactEChartsCoreModule as unknown as { default?: ComponentType<any> }).default
  ?? ReactEChartsCoreModule) as ComponentType<any>);

class PageErrorBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) { return { error }; }
  render() {
    if (this.state.error) return <div className="page"><div className="run-error"><AlertTriangle /><div><strong>页面模块加载失败</strong><p>{this.state.error.message}</p><button className="secondary" onClick={() => location.reload()}>重新加载</button></div></div></div>;
    return this.props.children;
  }
}

function App() {
  const { user, selectedProject: selected, createOpen: showCreate, configOpen: showConfig,
    setUser, selectProject: setSelected, setCreateOpen: setShowCreate, setConfigOpen: setShowConfig } = useUIStore();
  const [initialized, setInitialized] = useState<boolean | null>(null);
  const [message, setMessage] = useState("");
  const projectQuery = useQuery({ queryKey: ["projects", user?.id], queryFn: api.projects, enabled: !!user });
  const projects = projectQuery.data || [];

  useEffect(() => {
    api.initStatus().then(({ initialized }) => {
      setInitialized(initialized);
      if (initialized) api.me().then(setUser).catch(() => undefined);
    }).catch(e => setMessage(e.message));
  }, []);
  async function refreshProjects() {
    try { await projectQuery.refetch(); } catch (e) { setMessage((e as Error).message); }
  }
  if (initialized === null) return <div className="splash"><Radar className="spin" /> 正在连接 VulnAgent…</div>;
  if (!initialized || !user) return <Auth initialized={initialized} onReady={(u) => { setInitialized(true); setUser(u); }} />;

  const active = projects.find(p => p.id === selected);
  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand"><div className="brand-mark"><ShieldCheck /></div><div><strong>VulnAgent</strong><span>安全分析平台</span></div></div>
        <nav>
          <button className={!selected && !showConfig ? "active" : ""} onClick={() => { setSelected(null); setShowConfig(false); }}><Boxes />项目空间</button>
          {user.role === "admin" && <button className={showConfig ? "active" : ""} onClick={() => { setShowConfig(true); setSelected(null); }}><Settings />系统配置</button>}
        </nav>
        <div className="account"><div className="avatar"><UserRound /></div><div><strong>{user.username}</strong><span>{user.role === "admin" ? "管理员" : "分析员"}</span></div><button title="退出" onClick={async () => { await api.logout(); setUser(null); }}><LogOut /></button></div>
      </aside>
      <main className="main">
        {message && <div className="toast"><AlertTriangle />{message}<button onClick={() => setMessage("")}><X /></button></div>}
        {showConfig ? <ConfigPanel onError={setMessage} /> : active ? (
          <PageErrorBoundary key={active.id}><ProjectDetail project={active} onBack={() => { setSelected(null); refreshProjects(); }} onError={setMessage} onRefresh={refreshProjects} /></PageErrorBoundary>
        ) : (
          <ProjectList projects={projects} onSelect={setSelected} onCreate={() => setShowCreate(true)} onRefresh={refreshProjects} onError={setMessage} />
        )}
      </main>
      {showCreate && <CreateProject onClose={() => setShowCreate(false)} onCreated={(p: Project) => { setShowCreate(false); refreshProjects(); setSelected(p.id); }} onError={setMessage} />}
    </div>
  );
}

function Auth({ initialized, onReady }: { initialized: boolean; onReady: (u: User) => void }) {
  const [form, setForm] = useState({ username: "", password: "", bootstrap_token: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setLoading(true); setError("");
    try {
      if (initialized) onReady(await api.login(form));
      else { await api.init(form); onReady(await api.login(form)); }
    } catch (e) { setError((e as Error).message); } finally { setLoading(false); }
  }
  return <div className="auth-page"><div className="auth-art"><div className="orb"><Radar /></div><h1>让每一条风险<br />都有证据可循</h1><p>面向源码项目的多智能体安全分析、确定性验证与攻击路径编排。</p><div className="feature-row"><span>隔离执行</span><span>全程留痕</span><span>可复核报告</span></div></div><form className="auth-card" onSubmit={submit}><div className="brand compact"><div className="brand-mark"><ShieldCheck /></div><strong>VulnAgent</strong></div><p className="eyebrow">{initialized ? "欢迎回来" : "首次部署"}</p><h2>{initialized ? "登录分析平台" : "初始化管理员"}</h2><label>用户名<input required minLength={3} value={form.username} onChange={e => setForm({ ...form, username: e.target.value })} placeholder="请输入用户名" /></label><label>密码<input required type="password" minLength={initialized ? 1 : 10} value={form.password} onChange={e => setForm({ ...form, password: e.target.value })} placeholder={initialized ? "请输入密码" : "至少 10 位"} /></label>{!initialized && <label>初始化令牌<input required value={form.bootstrap_token} onChange={e => setForm({ ...form, bootstrap_token: e.target.value })} placeholder="BOOTSTRAP_TOKEN" /></label>}{error && <div className="form-error">{error}</div>}<button className="primary wide" disabled={loading}>{loading ? "处理中…" : initialized ? "安全登录" : "完成初始化"}</button><small>凭证通过 HttpOnly 会话 Cookie 安全保存</small></form></div>;
}

function ProjectList({ projects, onSelect, onCreate, onRefresh, onError }: any) {
  const stats = useMemo(() => ({ running: projects.filter((p: Project) => p.project_status === "running").length, done: projects.filter((p: Project) => p.project_status === "completed").length }), [projects]);
  async function remove(e: React.MouseEvent, id: number) {
    e.stopPropagation(); if (!confirm("确定删除该项目及其运行数据吗？")) return;
    try { await api.remove(id); onRefresh(); } catch (e) { onError((e as Error).message); }
  }
  return <div className="page"><header className="page-head"><div><p className="eyebrow">WORKSPACE</p><h1>安全评估项目</h1><p>创建分析任务，持续跟踪漏洞证据与攻击路径。</p></div><button className="primary" onClick={onCreate}><Plus />新建项目</button></header><section className="metrics"><article><Radar /><div><strong>{projects.length}</strong><span>全部项目</span></div></article><article><Activity /><div><strong>{stats.running}</strong><span>正在分析</span></div></article><article><CheckCircle2 /><div><strong>{stats.done}</strong><span>已完成评估</span></div></article></section><section className="panel"><div className="panel-title"><div><h2>最近项目</h2><p>按最后更新时间排序</p></div></div>{projects.length === 0 ? <div className="empty"><FileCode2 /><h3>还没有分析项目</h3><p>从本地源码目录或 Git 仓库开始第一次评估。</p><button className="primary" onClick={onCreate}><Plus />创建项目</button></div> : <div className="project-grid">{projects.map((p: Project) => <article className="project-card" key={p.id} onClick={() => onSelect(p.id)}><div className="card-top"><div className="source-icon"><FileCode2 /></div><Status value={p.project_status} /></div><h3>{p.project_name}</h3><p className="source-path">{p.source_path}</p><div className="card-meta"><span>{p.source_type === "git" ? "Git 仓库" : "本地目录"}</span><span>{new Date(p.updated_at).toLocaleString("zh-CN")}</span></div><footer><span>查看评估详情</span><div><button className="icon danger" title="删除" onClick={e => remove(e, p.id)}><Trash2 /></button><ChevronRight /></div></footer></article>)}</div>}</section></div>;
}

function CreateProject({ onClose, onCreated, onError }: any) {
  const [form, setForm] = useState({ project_name: "", source_type: "local", source_path: "", task_content: "执行完整源码安全评估", isolation_type: "safe_demo" });
  const [loading, setLoading] = useState(false);
  async function submit(e: React.FormEvent) { e.preventDefault(); setLoading(true); try { onCreated(await api.createProject(form)); } catch (e) { onError((e as Error).message); } finally { setLoading(false); } }
  return <div className="modal-backdrop" onMouseDown={onClose}><form className="modal" onSubmit={submit} onMouseDown={e => e.stopPropagation()}><header><div><p className="eyebrow">NEW ASSESSMENT</p><h2>新建安全评估</h2></div><button type="button" className="icon" onClick={onClose}><X /></button></header><div className="form-grid"><label>项目名称<input required value={form.project_name} onChange={e => setForm({ ...form, project_name: e.target.value })} placeholder="例如：支付服务安全评估" /></label><label>源码类型<select value={form.source_type} onChange={e => setForm({ ...form, source_type: e.target.value })}><option value="local">本地目录</option><option value="git">Git 仓库</option></select></label><label className="full">源码位置<input required value={form.source_path} onChange={e => setForm({ ...form, source_path: e.target.value })} placeholder={form.source_type === "git" ? "https://github.com/org/repo.git" : "E:\\projects\\your-app"} /></label><label className="full">评估目标<textarea rows={4} value={form.task_content} onChange={e => setForm({ ...form, task_content: e.target.value })} /></label><label>隔离模式<select value={form.isolation_type} onChange={e => setForm({ ...form, isolation_type: e.target.value })}><option value="safe_demo">安全演示模式</option><option value="docker">Docker 隔离</option></select></label></div><footer><button type="button" className="secondary" onClick={onClose}>取消</button><button className="primary" disabled={loading}>{loading ? "创建中…" : "创建评估"}</button></footer></form></div>;
}

function ProjectDetail({ project: initial, onBack, onError, onRefresh }: any) {
  const [project, setProject] = useState<Project>(initial);
  const [tab, setTab] = useState<Tab>("overview");
  const [data, setData] = useState<Record<string, any>>({});
  const [loading, setLoading] = useState(false);
  async function refresh() {
    try {
      const [p, stages, workers, vulnerabilities, paths, logs, resources] = await Promise.all([
        api.project(project.id), api.section(project.id, "stages"), api.section(project.id, "workers"),
        api.section(project.id, "vulnerabilities"), api.section(project.id, "attack-paths"),
        api.section(project.id, "logs"), api.section(project.id, "resources")
      ]);
      setProject(p); setData((d: any) => ({ ...d, stages, workers, vulnerabilities, paths, logs, resources }));
      if (p.project_status === "completed") api.section(project.id, "report").then(report => setData((d: any) => ({ ...d, report }))).catch(() => undefined);
    } catch (e) { onError((e as Error).message); }
  }
  useEffect(() => { refresh(); }, [project.id]);
  useEffect(() => {
    if (project.project_status !== "running") return;
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${scheme}://${location.host}/api/projects/${project.id}/stream`);
    ws.onmessage = () => refresh();
    const timer = setInterval(refresh, 2500);
    return () => { clearInterval(timer); ws.close(); };
  }, [project.id, project.project_status]);
  async function action(kind: "start" | "stop") { setLoading(true); try { await api[kind](project.id); await refresh(); onRefresh(); } catch (e) { onError((e as Error).message); } finally { setLoading(false); } }
  const vulns = (data.vulnerabilities || []) as RecordData[];
  const tabs: [Tab, string, any][] = [["overview", "运行概览", Activity], ["workers", "Worker", Boxes], ["vulnerabilities", `漏洞 ${vulns.length}`, AlertTriangle], ["paths", "攻击路径", Network], ["report", "分析报告", FileText], ["logs", "运行日志", Terminal]];
  return <div className="page detail"><button className="back" onClick={onBack}><ArrowLeft />返回项目</button><header className="project-head"><div className="source-icon large"><FileCode2 /></div><div className="grow"><div className="title-line"><h1>{project.project_name}</h1><Status value={project.project_status} /></div><p>{project.task_content}</p><span className="mono">{project.source_path}</span></div>{project.project_status === "running" ? <button className="secondary stop" disabled={loading} onClick={() => action("stop")}><Square />停止</button> : <button className="primary" disabled={loading} onClick={() => action("start")}><Play />{project.project_status === "completed" ? "重新评估" : "开始评估"}</button>}</header><div className="tabs">{tabs.map(([key, name, Icon]) => <button key={key} className={tab === key ? "active" : ""} onClick={() => setTab(key)}><Icon />{name}</button>)}</div><section className="tab-content">{tab === "overview" && <Overview project={project} data={data} />}{tab === "workers" && <Workers items={data.workers || []} />}{tab === "vulnerabilities" && <Vulnerabilities items={vulns} />}{tab === "paths" && <Paths items={data.paths || []} />}{tab === "report" && <Report project={project} report={data.report} />}{tab === "logs" && <Logs items={data.logs || []} />}</section></div>;
}

function Overview({ project, data }: any) {
  const stages = data.stages || [], vulns = data.vulnerabilities || [], resources = data.resources || [];
  const failure = [...stages, ...(data.workers || [])].find((item: any) => item.error_message)?.error_message;
  return <>{failure && project.project_status === "failed" && <div className="run-error"><AlertTriangle /><div><strong>本轮评估失败</strong><p>{failure}</p></div></div>}{failure && project.project_status === "stopped" && <div className="run-notice"><AlertTriangle /><div><strong>上次评估已中止</strong><p>{failure}</p></div></div>}<div className="summary-grid"><article><span>评估状态</span><strong>{statusNames[project.project_status] || project.project_status}</strong><small>{project.environment_id ? `环境 ${project.environment_id.slice(0, 8)}` : project.project_status === "created" ? "启动评估后分配隔离环境" : "未成功创建隔离环境"}</small></article><article><span>发现漏洞</span><strong>{vulns.length}</strong><small>高危 {vulns.filter((v: any) => ["critical", "high"].includes(v.risk_level)).length} 项</small></article><article><span>Worker 任务</span><strong>{(data.workers || []).length}</strong><small>按角色最小工具授权</small></article><article><span>Token 消耗</span><strong>{resources.reduce((n: number, r: any) => n + r.token_count, 0)}</strong><small>本轮累计</small></article></div><div className="panel timeline"><div className="panel-title"><div><h2>评估流水线</h2><p>阶段严格串行，状态与结果实时同步</p></div></div><div className="stage-row">{stages.length ? stages.map((s: any, i: number) => <div className={`stage ${s.stage_status}`} key={s.id}><div className="stage-dot">{s.stage_status === "success" ? <CheckCircle2 /> : <CircleDot />}</div><span>{stageNames[s.stage_name] || s.stage_name}</span><small>{statusNames[s.stage_status] || s.stage_status}</small>{i < stages.length - 1 && <i />}</div>) : <div className="empty-inline">启动评估后，这里将显示完整的阶段执行轨迹。</div>}</div></div>{resources.length > 0 && <ResourceChart resources={resources} />}</>;
}

function ResourceChart({ resources }: { resources: RecordData[] }) {
  const labels = resources.map(r => new Date(r.recorded_at).toLocaleTimeString("zh-CN"));
  const option = { tooltip: { trigger: "axis" }, legend: { data: ["CPU %", "内存 MB"] },
    grid: { left: 45, right: 25, top: 45, bottom: 35 }, xAxis: { type: "category", data: labels },
    yAxis: { type: "value" }, series: [
      { name: "CPU %", type: "line", smooth: true, data: resources.map(r => r.cpu_usage), color: "#087c72" },
      { name: "内存 MB", type: "line", smooth: true, data: resources.map(r => r.memory_usage), color: "#d38b35" }
    ] };
  return <div className="panel resource-chart"><div className="panel-title"><div><h2>资源使用趋势</h2><p>任务执行期间的隔离环境指标</p></div></div><ReactEChartsCore echarts={echarts} option={option} style={{ height: 280 }} /></div>;
}

function Workers({ items }: { items: RecordData[] }) { return <div className="panel"><div className="panel-title"><div><h2>智能体执行记录</h2><p>每个 Worker 仅能使用角色白名单内的工具</p></div></div>{!items.length ? <Empty text="尚无 Worker 执行记录" /> : <div className="list">{items.map(w => <article className="list-item" key={w.id}><div className="source-icon"><Boxes /></div><div className="grow"><div className="title-line"><h3>{w.worker_role}</h3><Status value={w.task_status} /></div><p>{w.task_content}</p>{w.result_summary && <pre>{w.result_summary}</pre>}</div></article>)}</div>}</div>; }
function Vulnerabilities({ items }: { items: RecordData[] }) { return <div className="panel"><div className="panel-title"><div><h2>漏洞证据清单</h2><p>规则、代码位置、触发条件与验证结论统一留痕</p></div></div>{!items.length ? <Empty text="暂未发现漏洞" /> : <div className="table-wrap"><table><thead><tr><th>风险</th><th>漏洞</th><th>代码位置</th><th>规则</th><th>验证</th></tr></thead><tbody>{items.map(v => <tr key={v.id}><td><Risk value={v.risk_level} /></td><td><strong>{v.vuln_code} · {v.vuln_title}</strong><small>{v.condition_text}</small></td><td className="mono">{v.file_path}:{v.line_number || "-"}</td><td>{v.rule_id}</td><td><Status value={v.verify_status} /></td></tr>)}</tbody></table></div>}</div>; }
function Paths({ items }: { items: RecordData[] }) { return <div className="panel"><div className="panel-title"><div><h2>攻击路径</h2><p>将已确认的高风险节点串联为可审计链路</p></div></div>{!items.length ? <Empty text="尚未形成攻击路径" /> : <div className="path-list">{items.map(p => <article key={p.id}><header><Network /><div><span>{p.path_code}</span><h3>{p.path_title}</h3></div></header><p>{p.path_summary}</p><div className="path-steps">{p.items.map((x: any) => <div key={x.step_order}><b>{x.step_order}</b><span>{x.step_text}</span></div>)}</div><footer><strong>最终影响</strong><span>{p.final_impact_text}</span></footer></article>)}</div>}</div>; }
function Report({ project, report }: any) { return <div className="panel report"><div className="panel-title"><div><h2>安全评估报告</h2><p>自动汇总证据、验证状态与攻击路径</p></div>{report && <a className="secondary" href={`/api/projects/${project.id}/report/download`}><FileText />下载 Markdown</a>}</div>{!report ? <Empty text={project.project_status === "running" ? "报告将在评估完成后生成" : "尚未生成报告"} /> : <div className="report-body" dangerouslySetInnerHTML={{ __html: report.report_html }} />}</div>; }
function Logs({ items }: { items: RecordData[] }) { return <div className="terminal panel"><div className="terminal-head"><span></span><span></span><span></span><b>runtime.log</b></div><div className="terminal-body">{items.length ? items.map(x => <div key={x.id}><time>{new Date(x.created_at).toLocaleTimeString("zh-CN")}</time><em>[{x.log_level}]</em><span>{x.log_content}</span></div>) : <p>等待运行日志…</p>}</div></div>; }

function ConfigPanel({ onError }: any) {
  const [form, setForm] = useState({ max_concurrent_tasks: 4, default_timeout_seconds: 600, retention_days: 30 });
  const [users, setUsers] = useState<RecordData[]>([]);
  const [newUser, setNewUser] = useState({ username: "", password: "", role: "user" });
  const loadUsers = () => api.users().then(setUsers).catch(e => onError(e.message));
  useEffect(() => { api.config().then(c => setForm({ max_concurrent_tasks: +(c.max_concurrent_tasks || 4), default_timeout_seconds: +(c.default_timeout_seconds || 600), retention_days: +(c.retention_days || 30) })).catch(e => onError(e.message)); loadUsers(); }, []);
  async function save(e: React.FormEvent) { e.preventDefault(); try { await api.updateConfig(form); onError("配置已保存"); } catch (e) { onError((e as Error).message); } }
  async function addUser(e: React.FormEvent) { e.preventDefault(); try { await api.createUser(newUser); setNewUser({ username: "", password: "", role: "user" }); loadUsers(); } catch (e) { onError((e as Error).message); } }
  async function toggleUser(item: RecordData) { try { await api.setUserStatus(item.id, item.status === "active" ? "disabled" : "active"); loadUsers(); } catch (e) { onError((e as Error).message); } }
  return <div className="page"><header className="page-head"><div><p className="eyebrow">ADMINISTRATION</p><h1>系统配置</h1><p>控制运行策略，并管理可访问平台的用户。</p></div></header><div className="admin-grid"><form className="panel config-form" onSubmit={save}><div className="panel-title"><div><h2>运行策略</h2><p>任务调度与数据生命周期</p></div></div><div className="config-body"><label>最大并发任务数<input type="number" min="1" max="32" value={form.max_concurrent_tasks} onChange={e => setForm({ ...form, max_concurrent_tasks: +e.target.value })} /><small>允许同时运行的评估任务数量</small></label><label>默认超时时间（秒）<input type="number" min="10" max="3600" value={form.default_timeout_seconds} onChange={e => setForm({ ...form, default_timeout_seconds: +e.target.value })} /><small>单阶段执行的最大等待时间</small></label><label>数据保留天数<input type="number" min="1" max="3650" value={form.retention_days} onChange={e => setForm({ ...form, retention_days: +e.target.value })} /><small>评估结果与运行日志的保留周期</small></label><button className="primary">保存配置</button></div></form><section className="panel user-panel"><div className="panel-title"><div><h2>用户与权限</h2><p>管理员可创建和停用平台账户</p></div></div><form className="user-create" onSubmit={addUser}><input required minLength={3} placeholder="用户名" value={newUser.username} onChange={e => setNewUser({ ...newUser, username: e.target.value })} /><input required minLength={10} type="password" placeholder="初始密码（至少 10 位）" value={newUser.password} onChange={e => setNewUser({ ...newUser, password: e.target.value })} /><select value={newUser.role} onChange={e => setNewUser({ ...newUser, role: e.target.value })}><option value="user">普通用户</option><option value="admin">管理员</option></select><button className="primary"><Plus />添加</button></form><div className="user-list">{users.map(item => <div key={item.id}><div className="avatar"><UserRound /></div><div className="grow"><strong>{item.username}</strong><span>{item.role === "admin" ? "管理员" : "普通用户"}</span></div><Status value={item.status} /><button className="secondary" onClick={() => toggleUser(item)}>{item.status === "active" ? "停用" : "启用"}</button></div>)}</div></section></div></div>;
}
function Status({ value }: { value: string }) { return <span className={`status ${value}`}><i />{statusNames[value] || value}</span>; }
function Risk({ value }: { value: string }) { return <span className={`risk ${value}`}>{value.toUpperCase()}</span>; }
function Empty({ text }: { text: string }) { return <div className="empty compact-empty"><Radar /><p>{text}</p></div>; }
export default App;

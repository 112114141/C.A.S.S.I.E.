import { useEffect, useState } from 'react'
import { getConfig, saveConfig } from './api'

export default function SettingsModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [cfg, setCfg] = useState<any>(null)
  const [key, setKey] = useState('')
  const [msg, setMsg] = useState('')

  useEffect(() => {
    if (open) getConfig().then(setCfg).catch((e) => setMsg(String(e)))
  }, [open])

  if (!open) return null
  const save = async () => {
    setMsg('')
    try {
      const res = await saveConfig({
        api_base: cfg.api_base, model_name: cfg.model_name,
        no_llm: !!cfg.no_llm, engine: cfg.engine,
        ...(key ? { api_key: key } : {}),
      })
      setCfg({ ...cfg, api_key_set: !!key || cfg.api_key_set })
      setKey('')
      setMsg(`${res.note}（llm_ready=${res.llm_ready}）`)
    } catch (e) { setMsg(String(e)) }
  }

  return (
    <div className="modal-mask" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="row-between"><b>模型配置（API Key）</b>
          <button className="link" onClick={onClose}>关闭</button></div>
        {!cfg ? <div className="muted small">读取中…</div> : (
          <div className="cfg-grid">
            <label>API Base<input value={cfg.api_base ?? ''} onChange={(e) => setCfg({ ...cfg, api_base: e.target.value })} /></label>
            <label>API Key<input type="password" value={key} placeholder={cfg.api_key_set ? '已设置（留空则不修改）' : '未设置'}
              onChange={(e) => setKey(e.target.value)} /></label>
            <label>模型名<input value={cfg.model_name ?? ''} onChange={(e) => setCfg({ ...cfg, model_name: e.target.value })} /></label>
            <label>引擎
              <select value={cfg.engine ?? 'auto'} onChange={(e) => setCfg({ ...cfg, engine: e.target.value })}>
                <option value="auto">auto（ReAct 优先，失败降级）</option>
                <option value="react">react</option>
                <option value="workflow">workflow</option>
                <option value="rule">rule</option>
              </select>
            </label>
            <label className="cfg-check"><input type="checkbox" checked={!!cfg.no_llm}
              onChange={(e) => setCfg({ ...cfg, no_llm: e.target.checked })} /> NO_LLM（无模型模式）</label>
          </div>
        )}
        {msg && <div className="muted small">{msg}</div>}
        <div className="row-between" style={{ marginTop: 8 }}>
          <span className="muted small">保存到 backend/.env，下一次事件生效（无需重启）</span>
          <button className="btn primary" onClick={save} disabled={!cfg}>保存</button>
        </div>
      </div>
    </div>
  )
}

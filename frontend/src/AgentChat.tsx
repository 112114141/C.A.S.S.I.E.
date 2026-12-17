interface Msg { ts?: string; from: string; to: string; topic?: string; content: string }

export default function AgentChat({ messages }: { messages?: Msg[] }) {
  const list = messages ?? []
  return (
    <div className="card chat">
      <div className="row-between"><b>Agent 对话</b>
        <span className="muted small">{list.length} 条 · CDM/DSM/PAS/SMH 协作消息</span></div>
      {list.length === 0 && <div className="muted small">跑一次事件后，Agent 之间的任务交接会显示在这里</div>}
      <div className="chat-list">
        {list.map((m, i) => (
          <div className="chat-line" key={i}>
            <span className="chat-from">{m.from}</span>
            <span className="chat-arrow">→</span>
            <span className="chat-to">{m.to}</span>
            <span className="chat-topic muted small">{m.topic}</span>
            <div className="chat-content">{m.content}</div>
          </div>
        ))}
      </div>
    </div>
  )
}

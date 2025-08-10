export default function MessageBubble({ role, text }) {
  const isUser = role === "user";
  return (
    <div className={`bubble-row ${isUser ? "right" : "left"}`}>
      {!isUser && <div className="avatar" aria-hidden>🤖</div>}
      <div className={`bubble ${isUser ? "user" : "bot"}`}>
        <div className="bubble-head">{isUser ? "You" : "HR Bot"}</div>
        {text}
      </div>
      {isUser && <div className="avatar" aria-hidden>🧑</div>}
    </div>
  );
}
  
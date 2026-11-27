export function LoadingBlock({ label = "Loading..." }: { label?: string }) {
  return <div className="state-block"><span className="spinner" />{label}</div>;
}

export function EmptyBlock({ title, body }: { title: string; body?: string }) {
  return (
    <div className="state-block empty">
      <strong>{title}</strong>
      {body && <span>{body}</span>}
    </div>
  );
}

export function ErrorBlock({ message }: { message: string }) {
  return <div className="state-block error">{message}</div>;
}

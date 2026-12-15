import {
  AlertCircle,
  ArrowUpRight,
  Box,
  CircleHelp,
  Inbox,
} from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

export function Button({
  kind = "",
  className = "",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  kind?: "primary" | "danger" | "";
}) {
  return <button {...props} className={`button ${kind} ${className}`} />;
}
export function Card({
  title,
  description,
  action,
  children,
  className = "",
}: {
  title: string;
  description?: string;
  action?: ReactNode;
  children?: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className}`}>
      <div className="card-head">
        <div>
          <h2>{title}</h2>
          {description && <p>{description}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
export function Badge({
  tone = "info",
  children,
}: {
  tone?: string;
  children: ReactNode;
}) {
  return (
    <span className={`badge ${tone}`}>
      <i />
      {children}
    </span>
  );
}
export function Empty({
  title,
  text,
  error = false,
}: {
  title: string;
  text?: string;
  error?: boolean;
}) {
  const Icon = error ? AlertCircle : Inbox;
  return (
    <div className="empty" role={error ? "alert" : undefined}>
      <Icon size={22} />
      <strong>{title}</strong>
      {text && <p>{text}</p>}
    </div>
  );
}
export function Skeleton() {
  return (
    <div className="skeleton-group" role="status" aria-label="Loading">
      <span />
      <span />
      <span />
    </div>
  );
}
export function Metric({
  name,
  amount,
  detail,
  icon,
  tone,
}: {
  name: string;
  amount: ReactNode;
  detail: ReactNode;
  icon?: ReactNode;
  tone?: string;
}) {
  return (
    <section className="metric card">
      <div className="metric-top">
        <span className={`metric-icon ${tone || "info"}`}>
          {icon || <Box size={17} />}
        </span>
        <span>{name}</span>
      </div>
      <div className="metric-value">{amount}</div>
      <div className="metric-detail">{detail}</div>
    </section>
  );
}
export function LinkButton({
  to,
  children,
}: {
  to: string;
  children: ReactNode;
}) {
  return (
    <a className="link-button" href={`#${to}`}>
      {children}
      <ArrowUpRight size={14} />
    </a>
  );
}
export function Table({
  headings,
  rows,
}: {
  headings: string[];
  rows: ReactNode[][];
}) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {headings.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index}>
              {row.map((cell, i) => (
                <td key={i}>{cell}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Tooltip({ children }: { children: string }) {
  return (
    <span className="help" tabIndex={0} aria-label={children}>
      <CircleHelp size={15} />
      <span role="tooltip">{children}</span>
    </span>
  );
}
export function Dialog({
  title,
  children,
  onClose,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
}) {
  return (
    <dialog
      ref={(element) => {
        if (element && !element.open) element.showModal();
      }}
      onCancel={onClose}
      aria-label={title}
      className="dialog"
    >
      <h2>{title}</h2>
      {children}
      <Button onClick={onClose}>Cancel</Button>
    </dialog>
  );
}

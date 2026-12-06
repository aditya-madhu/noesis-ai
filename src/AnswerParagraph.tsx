import type {ReactNode} from "react";

type Claim = {claim: string; id: number; also?: {id: number}[]};

function body(text: string): ReactNode {
  const lines = text.trim().split(/\r?\n/).map(line => line.trim()).filter(Boolean);
  if (lines.length > 1 && lines.every(line => /^[-*•]\s+/.test(line))) {
    return <ul>{lines.map((line,i) => <li key={i}>{line.slice(2)}</li>)}</ul>;
  }
  if (lines.length > 1 && lines.every(line => /^\d+[.)]\s+/.test(line))) {
    return <ol>{lines.map((line,i) => <li key={i}>{line.replace(/^\d+[.)]\s+/,"")}</li>)}</ol>;
  }
  if (lines.length > 1 && lines.every(line => line.includes("|"))) {
    const rows = lines.map(line => line.replace(/^\||\|$/g,"").split("|").map(cell => cell.trim()));
    const [header,...data] = rows;
    if (header.length >= 2 && data.every(row => row.length === header.length)) {
      return <div className="tablewrap"><table>
        <thead><tr>{header.map((cell,i) => <th key={i}>{cell}</th>)}</tr></thead>
        <tbody>{data.filter(row => !row.every(cell => /^:?-+:?$/.test(cell))).map((row,i) =>
          <tr key={i}>{row.map((cell,j) => <td key={j}>{cell}</td>)}</tr>)}</tbody>
      </table></div>;
    }
  }
  return <span style={{whiteSpace:"pre-line"}}>{text}</span>;
}

export function AnswerParagraph({claim}: {claim: Claim}) {
  const ids = new Set([claim.id,...(claim.also ?? []).map(ref => ref.id)]);
  return <div className="answer-paragraph">{body(claim.claim)}{" "}
    {[...ids].map(id => <a key={id} aria-label={`Read source ${id}`} href={`#source-${id}`}>[S{id}] </a>)}
  </div>;
}

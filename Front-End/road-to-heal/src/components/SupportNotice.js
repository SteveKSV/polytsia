import React from 'react';

/** Блок підтримки: показується, коли бекенд повертає `support` (тривога або смуток ≥ порога). */
export function SupportNotice({ support }) {
  if (!support) return null;
  return (
    <div className="support-notice" role="note">
      <p>{support.message}</p>
      <ul>
        {(support.resources || []).map((r) => (
          <li key={r.name}>
            <strong>{r.name}</strong>:{' '}
            <a href={`tel:${String(r.phone).replace(/\s+/g, '')}`}>{r.phone}</a>
            {r.hours ? ` · ${r.hours}` : ''}
          </li>
        ))}
      </ul>
    </div>
  );
}

import { useCallback, useRef, useState } from 'react';
import Logo from './Logo';

export default function Header() {
  const [copyLabel, setCopyLabel] = useState<'copy' | 'copied'>('copy');
  const timerRef = useRef<number | null>(null);

  const copyPath = useCallback(() => {
    navigator.clipboard.writeText(window.location.href).then(() => {
      setCopyLabel('copied');
      if (timerRef.current) window.clearTimeout(timerRef.current);
      timerRef.current = window.setTimeout(() => setCopyLabel('copy'), 1400);
    });
  }, []);

  return (
    <header className="border-0 border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-3xl items-center justify-between px-4 py-3">
        <a href="#/" className="flex items-center gap-2">
          <Logo />
          <span className="text-[15px] font-medium text-slate-900">lifeline</span>
        </a>
        <button
          type="button"
          className={copyLabel === 'copied' ? 'text-[12px] text-emerald-700' : 'text-[12px] text-slate-500 hover:text-slate-900'}
          onClick={copyPath}
        >
          {copyLabel === 'copied' ? 'link copied' : 'copy link'}
        </button>
      </div>
    </header>
  );
}
'use client';

import Link from 'next/link';
import { DownloadButton } from './DownloadButton';

export function TopNav() {
  return (
    <header
      className="mf-gh"
      data-mf-gh="v4"
      data-fixed="1"
      style={
        {
          '--mf-gh-bg': '#FCFAF6',
          '--mf-gh-ink': '#241A12',
          '--mf-gh-muted': '#5C4B3D',
          '--mf-gh-line': '#E3DBD0',
          '--mf-gh-accent': '#E05E0A',
          '--mf-gh-home': '#E05E0A',
        } as React.CSSProperties
      }
    >
      <div className="mf-gh-row1">
        <a
          className="mf-gh-home"
          href="https://mangofolio.com/?utm_source=brain&utm_medium=brand"
          aria-label="mangofolio 主站"
        >
          <img src="/favicon.svg" width="24" height="24" alt="" />
          <span>mangofolio</span>
        </a>
        <span className="mf-gh-hair" aria-hidden="true" />
        <Link href="/" className="mf-gh-name">
          投资大脑<em>· 守得住</em>
        </Link>
        <button
          className="mf-gh-burger"
          type="button"
          aria-label="展开本站菜单"
          onClick={(e) => e.currentTarget.closest('.mf-gh')?.classList.toggle('is-open')}
        >
          ☰
        </button>
      </div>
      <div className="mf-gh-row2">
        <nav className="mf-gh-nav" aria-label="本站导航">
          <Link href="/#features">功能</Link>
          <Link href="/#coaching">学习辅导</Link>
          <Link href="/try">试聊</Link>
        </nav>
        <div style={{ marginLeft: 'auto' }}>
          <DownloadButton variant="ghost" />
        </div>
      </div>
    </header>
  );
}

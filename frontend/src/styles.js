import { css, svg, html } from "lit";

export const icon = (path) =>
  html`<svg viewBox="0 0 24 24" aria-hidden="true">${svg`<path d=${path}></path>`}</svg>`;

export const shared = css`
  * { box-sizing: border-box; }
  [hidden] { display: none !important; }
  svg { width: 24px; height: 24px; fill: currentColor; display: block; flex: none; }
  header {
    display: flex; align-items: center; gap: 4px; flex: none;
    min-height: var(--header-height, 56px); padding: 0 4px;
    background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, var(--text-primary-color, #fff));
    border-bottom: var(--app-header-border-bottom, none);
  }
  h1 {
    flex: 1; min-width: 0; margin: 0 8px; font-size: 20px; font-weight: 400;
    overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  button { font: inherit; color: inherit; cursor: pointer; }
  button:disabled { opacity: 0.5; cursor: default; }
  :focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  header :focus-visible { outline-color: currentColor; outline-offset: -4px; }
  .icon-button {
    display: inline-flex; align-items: center; justify-content: center; flex: none;
    width: 48px; height: 48px; padding: 0; border: 0; border-radius: 50%; background: none;
  }
  .button {
    min-height: 44px; padding: 0 20px; border: 0; border-radius: 22px;
    background: var(--primary-color); color: var(--text-primary-color, #fff);
  }
  .message { padding: 32px 16px; text-align: center; color: var(--secondary-text-color); }
  .message p { max-width: 42ch; margin: 0 auto 16px; line-height: 1.5; }
  .tag {
    display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px; border: 0;
    border-radius: 12px; font-size: 12px; line-height: 1.5; max-width: 100%;
    background: var(--secondary-background-color); color: var(--primary-text-color);
  }
  .progress { height: 3px; flex: none; overflow: hidden; }
  .progress.active::before {
    content: ""; display: block; height: 100%; width: 40%;
    background: var(--primary-color); animation: slide 1.1s ease-in-out infinite;
  }
  @keyframes slide { from { transform: translateX(-100%); } to { transform: translateX(250%); } }
  @media (prefers-reduced-motion: reduce) {
    .progress.active::before { width: 100%; animation: none; }
  }
`;

/** A tag in its Paperless colour. */
export const tagStyle = (tag) =>
  tag.color ? `background:${tag.color};color:${tag.text_color ?? "inherit"}` : "";

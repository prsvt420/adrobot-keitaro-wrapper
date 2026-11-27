import { Component } from '@angular/core';

@Component({
  selector: 'app-arrow-icon',
  host: { 'aria-hidden': 'true' },
  template: `
    <svg viewBox="0 0 24 24" fill="none" focusable="false">
      <path d="M7 17 17 7M7 7h10v10" />
    </svg>
  `,
  styles: `
    :host {
      display: inline-flex;
      width: 16px;
      height: 16px;
      flex: 0 0 16px;
      vertical-align: middle;
    }
    svg {
      width: 100%;
      height: 100%;
      stroke: currentColor;
      stroke-width: 1.75;
      stroke-linecap: round;
      stroke-linejoin: round;
    }
  `,
})
export class ArrowIcon {}

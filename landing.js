"use strict";
/* Zoink landing: statik tanıtım sayfası — indirme mantığı uygulanmaz.
   Tek küçük iş: footer'daki yılı güncelle (JS kapalıyken HTML'deki 2026 kalır). */
const $ = (s) => document.querySelector(s);
const yearEl = $("#year");
if (yearEl) yearEl.textContent = String(new Date().getFullYear());

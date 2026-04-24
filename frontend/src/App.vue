<template>
  <n-config-provider :theme="darkTheme" :theme-overrides="themeOverrides">
    <n-message-provider>
      <div class="app-layout">
        <!-- 侧边导航 -->
        <aside class="sidebar">
          <div class="sidebar-header">
            <!-- Lightning bolt SVG logo -->
            <svg class="logo-icon" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M13 2L4.5 13.5H11L10 22L20 10H13.5L13 2Z" fill="url(#logoGrad)" stroke="url(#logoGrad)" stroke-width="0.5" stroke-linejoin="round"/>
              <defs>
                <linearGradient id="logoGrad" x1="4.5" y1="2" x2="20" y2="22" gradientUnits="userSpaceOnUse">
                  <stop offset="0%" stop-color="#22c55e"/>
                  <stop offset="100%" stop-color="#16a34a"/>
                </linearGradient>
              </defs>
            </svg>
            <span class="app-name">OmniAgent</span>
          </div>
          <nav class="nav-list">
            <router-link to="/" class="nav-item" :class="{ active: $route.path === '/' }">
              <!-- Chat icon -->
              <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z"/>
              </svg>
              <span class="nav-label">对话</span>
            </router-link>
            <router-link to="/skills" class="nav-item" :class="{ active: $route.path === '/skills' }">
              <!-- Puzzle piece icon -->
              <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <path d="M20.59 13.41l-7.17 7.17a2 2 0 01-2.83 0L2 12V2h10l8.59 8.59a2 2 0 010 2.82z"/>
                <line x1="7" y1="7" x2="7.01" y2="7"/>
              </svg>
              <span class="nav-label">Skill 市场</span>
            </router-link>
            <router-link to="/memory" class="nav-item" :class="{ active: $route.path === '/memory' }">
              <!-- Database icon -->
              <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <ellipse cx="12" cy="5" rx="9" ry="3"/>
                <path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/>
                <path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>
              </svg>
              <span class="nav-label">记忆面板</span>
            </router-link>
            <router-link to="/workspace" class="nav-item" :class="{ active: $route.path === '/workspace' }">
              <!-- Monitor icon -->
              <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <rect x="2" y="3" width="20" height="14" rx="2" ry="2"/>
                <line x1="8" y1="21" x2="16" y2="21"/>
                <line x1="12" y1="17" x2="12" y2="21"/>
              </svg>
              <span class="nav-label">工作区</span>
            </router-link>
            <router-link to="/tasks" class="nav-item" :class="{ active: $route.path === '/tasks' }">
              <!-- List icon -->
              <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <line x1="8" y1="6" x2="21" y2="6"/>
                <line x1="8" y1="12" x2="21" y2="12"/>
                <line x1="8" y1="18" x2="21" y2="18"/>
                <line x1="3" y1="6" x2="3.01" y2="6"/>
                <line x1="3" y1="12" x2="3.01" y2="12"/>
                <line x1="3" y1="18" x2="3.01" y2="18"/>
              </svg>
              <span class="nav-label">任务中心</span>
            </router-link>
            <router-link to="/settings" class="nav-item" :class="{ active: $route.path === '/settings' }">
              <!-- Settings icon -->
              <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="12" cy="12" r="3"/>
                <path d="M19.4 15a1.65 1.65 0 00.33 1.82l.06.06a2 2 0 010 2.83 2 2 0 01-2.83 0l-.06-.06a1.65 1.65 0 00-1.82-.33 1.65 1.65 0 00-1 1.51V21a2 2 0 01-4 0v-.09A1.65 1.65 0 009 19.4a1.65 1.65 0 00-1.82.33l-.06.06a2 2 0 01-2.83-2.83l.06-.06A1.65 1.65 0 004.68 15a1.65 1.65 0 00-1.51-1H3a2 2 0 010-4h.09A1.65 1.65 0 004.6 9a1.65 1.65 0 00-.33-1.82l-.06-.06a2 2 0 012.83-2.83l.06.06A1.65 1.65 0 009 4.68a1.65 1.65 0 001-1.51V3a2 2 0 014 0v.09a1.65 1.65 0 001 1.51 1.65 1.65 0 001.82-.33l.06-.06a2 2 0 012.83 2.83l-.06.06A1.65 1.65 0 0019.4 9a1.65 1.65 0 001.51 1H21a2 2 0 010 4h-.09a1.65 1.65 0 00-1.51 1z"/>
              </svg>
              <span class="nav-label">设置</span>
            </router-link>
          </nav>

          <!-- 底部版本信息 -->
          <div class="sidebar-footer">
            <span class="version-tag">v0.1.0</span>
          </div>
        </aside>

        <!-- 主内容区 -->
        <main class="main-content">
          <!-- Canvas 粒子背景 -->
          <canvas id="particle-canvas"></canvas>
          <!-- 背景光效层 -->
          <div class="bg-glow bg-glow-1"></div>
          <div class="bg-glow bg-glow-2"></div>
          <div class="bg-glow bg-glow-3"></div>

          <!-- 霓虹网格扫描线 -->
          <div class="scanline-overlay"></div>

          <router-view />
        </main>
      </div>
    </n-message-provider>
  </n-config-provider>
</template>

<script setup lang="ts">
import { darkTheme } from 'naive-ui'
import { onMounted } from 'vue'

const themeOverrides = {
  common: {
    primaryColor: '#22c55e',
    primaryColorHover: '#16a34a',
    primaryColorPressed: '#15803d',
    primaryColorSuppl: '#4ade80',
  },
}

// === Canvas 粒子网络背景 ===
function initParticles() {
  const canvas = document.getElementById('particle-canvas') as HTMLCanvasElement
  if (!canvas) return
  const ctx = canvas.getContext('2d')
  if (!ctx) return

  function resize() {
    canvas.width = window.innerWidth
    canvas.height = window.innerHeight
  }
  resize()
  window.addEventListener('resize', resize)

  const particles: any[] = []
  const PARTICLE_COUNT = 90
  const CONNECTION_DIST = 160
  const ACCENT = '#22c55e'
  const ACCENT_B = '#3b82f6'

  for (let i = 0; i < PARTICLE_COUNT; i++) {
    particles.push({
      x: Math.random() * canvas.width,
      y: Math.random() * canvas.height,
      vx: (Math.random() - 0.5) * 0.4,
      vy: (Math.random() - 0.5) * 0.4,
      r: Math.random() * 2 + 1,
      color: Math.random() > 0.7 ? ACCENT_B : ACCENT,
      alpha: Math.random() * 0.5 + 0.3,
    })
  }

  let frame = 0
  function draw() {
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    frame++

    for (const p of particles) {
      p.x += p.vx
      p.y += p.vy
      if (p.x < 0 || p.x > canvas.width) p.vx *= -1
      if (p.y < 0 || p.y > canvas.height) p.vy *= -1

      // 粒子本体
      const glow = 0.6 + 0.4 * Math.sin(frame * 0.02 + p.x * 0.01)
      ctx.beginPath()
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2)
      ctx.fillStyle = p.color
      ctx.globalAlpha = p.alpha * glow
      ctx.fill()

      // 粒子光晕
      ctx.beginPath()
      ctx.arc(p.x, p.y, p.r * 4, 0, Math.PI * 2)
      const grd = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.r * 4)
      grd.addColorStop(0, p.color + '40')
      grd.addColorStop(1, 'transparent')
      ctx.fillStyle = grd
      ctx.globalAlpha = p.alpha * glow * 0.4
      ctx.fill()
    }

    // 连接线
    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const dx = particles[i].x - particles[j].x
        const dy = particles[i].y - particles[j].y
        const dist = Math.sqrt(dx * dx + dy * dy)
        if (dist < CONNECTION_DIST) {
          const alpha = (1 - dist / CONNECTION_DIST) * 0.25
          const pulse = 0.6 + 0.4 * Math.sin(frame * 0.015 + dist * 0.01)
          ctx.beginPath()
          ctx.moveTo(particles[i].x, particles[i].y)
          ctx.lineTo(particles[j].x, particles[j].y)
          ctx.strokeStyle = particles[i].color
          ctx.globalAlpha = alpha * pulse
          ctx.lineWidth = 0.8
          ctx.stroke()

          // 连线上流动光点
          if (dist < CONNECTION_DIST * 0.5 && Math.random() < 0.003) {
            const t = Math.random()
            const mx = particles[i].x + dx * t
            const my = particles[i].y + dy * t
            ctx.beginPath()
            ctx.arc(mx, my, 1.5, 0, Math.PI * 2)
            ctx.fillStyle = '#ffffff'
            ctx.globalAlpha = 0.8
            ctx.fill()
          }
        }
      }
    }

    ctx.globalAlpha = 1
    requestAnimationFrame(draw)
  }

  draw()
}

onMounted(() => {
  initParticles()
})
</script>

<style>
/* Google Fonts: Inter */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
  background: #050506;
  color: #ededef;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

/* ===================================================
   UI-UX-PRO-MAX 设计系统
   Style: Dark Mode (OLED) + AI Native — Developer Tool
   Primary: #050506 | Accent: #22c55e | Font: Inter
   =================================================== */
:root {
  /* 8dp 间距系统 */
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --space-10: 40px;

  /* OLED-optimized 背景层级 */
  --bg-deep:    #020203;
  --bg-base:    #050506;
  --bg-elevated:#0a0a0c;
  --bg-card:    rgba(255, 255, 255, 0.04);
  --bg-card-hover: rgba(255, 255, 255, 0.07);
  --surface:    rgba(255, 255, 255, 0.05);

  /* 文字层级 */
  --fg-primary:   #ededef;
  --fg-secondary: #8a8f98;
  --fg-muted:     #4a4f58;

  /* 边框 */
  --border:       rgba(255, 255, 255, 0.08);
  --border-hover: rgba(255, 255, 255, 0.15);

  /* 绿色 accent (Code dark + run green) */
  --accent:       #22c55e;
  --accent-dark:  #16a34a;
  --accent-glow:  rgba(34, 197, 94, 0.15);
  --accent-subtle:rgba(34, 197, 94, 0.08);

  /* 状态色 */
  --color-error:   #ef4444;
  --color-warning: #f59e0b;
  --color-info:    #3b82f6;
  --color-success: #22c55e;

  /* 圆角 */
  --radius-sm: 6px;
  --radius-md: 10px;
  --radius-lg: 16px;
  --radius-xl: 20px;

  /* 缓动曲线 */
  --ease-out:    cubic-bezier(0.16, 1, 0.3, 1);
  --ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1);
  --ease-in-out: cubic-bezier(0.4, 0, 0.2, 1);
}

.app-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--bg-deep);
}

/* 玻璃态侧边栏 */
.sidebar {
  width: 220px;
  background: rgba(10, 10, 12, 0.85);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  flex-shrink: 0;
  position: relative;
  z-index: 10;
}

/* 顶部渐变装饰线 */
.sidebar::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(34, 197, 94, 0.25), transparent);
}

.sidebar-header {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-5) var(--space-4);
  border-bottom: 1px solid var(--border);
}

/* SVG Logo — 多层霓虹光环 */
.logo-icon {
  width: 30px;
  height: 30px;
  flex-shrink: 0;
  filter:
    drop-shadow(0 0 4px rgba(34, 197, 94, 0.9))
    drop-shadow(0 0 10px rgba(34, 197, 94, 0.6))
    drop-shadow(0 0 22px rgba(34, 197, 94, 0.3));
  animation: logoNeon 3s ease-in-out infinite;
  position: relative;
  z-index: 2;
}

/* Logo 外圈光环 */
.logo-icon::before {
  content: '';
  position: absolute;
  inset: -6px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(34, 197, 94, 0.2) 0%, transparent 70%);
  animation: logoRing 3s ease-in-out infinite;
  z-index: -1;
}

/* Logo 内圈光晕 */
.logo-icon::after {
  content: '';
  position: absolute;
  inset: -12px;
  border-radius: 50%;
  border: 1px solid rgba(34, 197, 94, 0.15);
  animation: logoRingPulse 3s ease-in-out infinite;
  z-index: -1;
}

@keyframes logoNeon {
  0%, 100% {
    filter:
      drop-shadow(0 0 4px rgba(34, 197, 94, 0.9))
      drop-shadow(0 0 10px rgba(34, 197, 94, 0.6))
      drop-shadow(0 0 22px rgba(34, 197, 94, 0.3));
  }
  50% {
    filter:
      drop-shadow(0 0 6px rgba(34, 197, 94, 1))
      drop-shadow(0 0 16px rgba(34, 197, 94, 0.8))
      drop-shadow(0 0 35px rgba(34, 197, 94, 0.5))
      drop-shadow(0 0 60px rgba(34, 197, 94, 0.2));
  }
}

@keyframes logoRing {
  0%, 100% { opacity: 0.4; transform: scale(1); }
  50%       { opacity: 0.8; transform: scale(1.15); }
}

@keyframes logoRingPulse {
  0%, 100% { opacity: 0.2; transform: scale(1) rotate(0deg); }
  50%       { opacity: 0.5; transform: scale(1.2) rotate(180deg); }
}

.app-name {
  font-family: 'Inter', sans-serif;
  font-size: 16px;
  font-weight: 700;
  color: var(--fg-primary);
  letter-spacing: -0.03em;
}

.nav-list {
  display: flex;
  flex-direction: column;
  padding: var(--space-3);
  gap: 2px;
  flex: 1;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: 10px var(--space-3);
  border-radius: var(--radius-md);
  text-decoration: none;
  color: var(--fg-muted);
  font-size: 13.5px;
  font-weight: 500;
  transition: all 0.2s var(--ease-out);
  position: relative;
  overflow: hidden;
  cursor: pointer;
}

/* hover fill */
.nav-item::before {
  content: '';
  position: absolute;
  inset: 0;
  background: var(--surface);
  border-radius: var(--radius-md);
  opacity: 0;
  transition: opacity 0.2s;
}

.nav-item:hover {
  color: var(--fg-secondary);
  text-shadow: 0 0 10px rgba(255, 255, 255, 0.15);
}

.nav-item:hover::before {
  opacity: 1;
}

/* active state — 霓虹光刃 */
.nav-item.active {
  color: var(--accent);
  background: var(--accent-subtle);
  text-shadow: 0 0 12px rgba(34, 197, 94, 0.6);
}

.nav-item.active::after {
  content: '';
  position: absolute;
  left: 0;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 55%;
  background: linear-gradient(180deg, rgba(34, 197, 94, 0.3), rgba(34, 197, 94, 1), rgba(34, 197, 94, 0.3));
  border-radius: 0 3px 3px 0;
  box-shadow:
    0 0 8px rgba(34, 197, 94, 0.8),
    0 0 20px rgba(34, 197, 94, 0.5),
    0 0 40px rgba(34, 197, 94, 0.25);
  animation: neonBlade 2s ease-in-out infinite;
}

@keyframes neonBlade {
  0%, 100% {
    box-shadow:
      0 0 8px rgba(34, 197, 94, 0.8),
      0 0 20px rgba(34, 197, 94, 0.5),
      0 0 40px rgba(34, 197, 94, 0.25);
  }
  50% {
    box-shadow:
      0 0 12px rgba(34, 197, 94, 1),
      0 0 28px rgba(34, 197, 94, 0.7),
      0 0 55px rgba(34, 197, 94, 0.35),
      0 0 80px rgba(34, 197, 94, 0.15);
  }
}

/* SVG nav icon */
.nav-icon {
  width: 17px;
  height: 17px;
  flex-shrink: 0;
  position: relative;
  z-index: 1;
  transition: transform 0.2s var(--ease-spring), filter 0.2s;
}

.nav-item:hover .nav-icon {
  filter: drop-shadow(0 0 6px rgba(34, 197, 94, 0.6));
}

.nav-item.active .nav-icon {
  transform: scale(1.15);
  filter: drop-shadow(0 0 8px rgba(34, 197, 94, 0.9));
}

.nav-label {
  font-weight: 500;
  position: relative;
  z-index: 1;
}

/* 底部版本 */
.sidebar-footer {
  padding: var(--space-4);
  border-top: 1px solid var(--border);
}

.version-tag {
  font-size: 11px;
  color: var(--fg-muted);
  font-family: 'Inter', monospace;
  letter-spacing: 0.04em;
}

.main-content {
  flex: 1;
  overflow-y: auto;
  position: relative;
  overflow: hidden;
  background: var(--bg-base);
}

/* Canvas 粒子层 */
#particle-canvas {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 0;
  opacity: 0.7;
}

/* 背景动态光斑 — 赛博朋克多层叠加 */
.bg-glow {
  position: fixed;
  border-radius: 50%;
  filter: blur(130px);
  pointer-events: none;
  z-index: 0;
  animation: glowDrift 25s ease-in-out infinite alternate;
}

.bg-glow-1 {
  width: 700px;
  height: 700px;
  background: radial-gradient(circle, rgba(34, 197, 94, 0.12) 0%, rgba(34, 197, 94, 0.04) 40%, transparent 70%);
  top: -250px;
  right: -100px;
  animation-duration: 22s;
  mix-blend-mode: screen;
}

.bg-glow-2 {
  width: 500px;
  height: 500px;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.08) 0%, rgba(34, 197, 94, 0.03) 40%, transparent 70%);
  bottom: -200px;
  left: 300px;
  animation-duration: 28s;
  animation-direction: alternate-reverse;
  mix-blend-mode: screen;
}

.bg-glow-3 {
  width: 350px;
  height: 350px;
  background: radial-gradient(circle, rgba(16, 185, 129, 0.1) 0%, rgba(34, 197, 94, 0.05) 50%, transparent 70%);
  top: 40%;
  left: 40%;
  animation-duration: 18s;
  animation-direction: alternate;
  mix-blend-mode: color-dodge;
}

@keyframes glowDrift {
  0%   { transform: translate(0, 0) scale(1); opacity: 0.6; }
  25%  { transform: translate(40px, 20px) scale(1.1); opacity: 0.8; }
  50%  { transform: translate(20px, -40px) scale(0.95); opacity: 0.5; }
  75%  { transform: translate(-30px, 30px) scale(1.05); opacity: 0.7; }
  100% { transform: translate(50px, -20px) scale(1.12); opacity: 0.9; }
}

/* 网格扫描线叠加 */
.scanline-overlay {
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 1;
  background:
    repeating-linear-gradient(
      0deg,
      transparent,
      transparent 2px,
      rgba(34, 197, 94, 0.012) 2px,
      rgba(34, 197, 94, 0.012) 4px
    );
  animation: scanMove 8s linear infinite;
}

@keyframes scanMove {
  0%   { background-position: 0 0; }
  100% { background-position: 0 100px; }
}

/* 网格背景 */
.main-content::before {
  content: '';
  position: fixed;
  inset: 0;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.012) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.012) 1px, transparent 1px);
  background-size: 40px 40px;
  pointer-events: none;
  z-index: 0;
}

/* === 按钮涟漪 === */
button, .n-button {
  position: relative;
  overflow: hidden;
  cursor: pointer;
}

.ripple {
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.18);
  transform: scale(0);
  animation: rippleEffect 0.55s ease-out;
  pointer-events: none;
  width: 8px;
  height: 8px;
}

@keyframes rippleEffect {
  to {
    transform: scale(20);
    opacity: 0;
  }
}

/* === 全局滚动条 === */
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb {
  background: rgba(255, 255, 255, 0.08);
  border-radius: 3px;
}
::-webkit-scrollbar-thumb:hover {
  background: rgba(34, 197, 94, 0.25);
}

/* === Focus 可见性 === */
:focus-visible {
  outline: 2px solid rgba(34, 197, 94, 0.5);
  outline-offset: 2px;
}

/* === Naive UI 主题覆盖 — 霓虹按钮 === */
.n-button--primary-type {
  background: linear-gradient(135deg, #22c55e, #16a34a) !important;
  box-shadow:
    0 4px 14px rgba(34, 197, 94, 0.25),
    0 0 20px rgba(34, 197, 94, 0.12),
    inset 0 1px 0 rgba(255,255,255,0.2) !important;
  border: none !important;
  transition: all 0.2s var(--ease-out) !important;
  text-shadow: 0 1px 2px rgba(0,0,0,0.2) !important;
}

.n-button--primary-type:hover {
  box-shadow:
    0 6px 24px rgba(34, 197, 94, 0.4),
    0 0 40px rgba(34, 197, 94, 0.2),
    inset 0 1px 0 rgba(255,255,255,0.25) !important;
  transform: translateY(-2px);
  filter: brightness(1.08);
}

/* === 骨架屏脉冲 === */
@keyframes shimmer {
  0%   { background-position: -400px 0; }
  100% { background-position:  400px 0; }
}

.skeleton-shimmer {
  background: linear-gradient(
    90deg,
    rgba(255,255,255,0.02) 25%,
    rgba(255,255,255,0.05) 50%,
    rgba(255,255,255,0.02) 75%
  );
  background-size: 400px 100%;
  animation: shimmer 1.6s ease-in-out infinite;
}
</style>


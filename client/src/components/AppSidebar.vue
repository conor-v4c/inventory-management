<!--
  AppSidebar - left navigation for the app shell.
  Props:
    items: [{ to, label, icon, section? }]  (icon = key into ICONS, section = translated label)
    mode:  how the sidebar is presented; App derives it from the viewport tier (useBreakpoint):
             'inline'  full labeled sidebar in the layout grid (desktop)
             'rail'    72px icons-only rail in the layout grid (desktop collapsed, compact default)
             'overlay' full sidebar floating over content with a light backdrop (compact, expanded)
             'drawer'  off-canvas drawer, shown while `open` (mobile)
    open:  drawer visibility (only meaningful in 'drawer' mode)
    toggleLabel: label/tooltip for the footer expand/collapse button (App picks the wording per tier)
  Emits:
    toggle - footer button clicked (App collapses on desktop / opens-closes the overlay on compact)
    close  - dismiss request from the backdrop, the drawer close button, or focus leaving the overlay
  Exposes: focusToggle() so App can return focus to the footer button after the overlay closes.
  Esc is handled once, globally, in App.vue.
-->
<template>
  <!-- Backdrop for the mobile drawer (dark) and the compact overlay (light); click dismisses -->
  <div
    v-if="showBackdrop"
    :class="['sidebar-backdrop', { light: mode === 'overlay' }]"
    aria-hidden="true"
    @click="$emit('close')"
  />

  <aside
    ref="sidebarEl"
    :class="['sidebar', `mode-${mode}`, { rail: isRail, open: mode === 'drawer' && open }]"
    @focusout="onFocusOut"
  >
    <div class="sidebar-header">
      <div class="brand-mark" aria-hidden="true">{{ brandInitial }}</div>
      <div v-if="!isRail" class="brand-text">
        <span class="brand-name">{{ brandName }}</span>
        <span v-if="brandSubtitle" class="brand-subtitle">{{ brandSubtitle }}</span>
      </div>
      <button
        v-if="mode === 'drawer'"
        type="button"
        class="drawer-close"
        :aria-label="closeLabel"
        :title="closeLabel"
        @click="$emit('close')"
      >
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" v-html="ICONS.close" />
      </button>
    </div>

    <nav class="sidebar-nav" aria-label="Main">
      <template v-for="group in groupedItems" :key="group.section || 'default'">
        <div v-if="group.section && !isRail" class="nav-section">{{ group.section }}</div>
        <!-- Thin divider stands in for the section label in the icon rail -->
        <div v-else-if="group.section && isRail" class="nav-divider" aria-hidden="true" />
        <router-link
          v-for="item in group.items"
          :key="item.to"
          :to="item.to"
          custom
          v-slot="{ href, navigate, isActive, isExactActive }"
        >
          <!-- "/" would match every route with isActive, so the root link uses exact matching -->
          <a
            :href="href"
            :class="['nav-item', { active: item.to === '/' ? isExactActive : isActive }]"
            :aria-current="(item.to === '/' ? isExactActive : isActive) ? 'page' : undefined"
            :title="isRail ? item.label : undefined"
            @click="navigate"
          >
            <svg class="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                 stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"
                 v-html="ICONS[item.icon] || ICONS.default" />
            <!-- In the rail the label is visually hidden but still read by screen readers -->
            <span :class="['nav-label', { 'sr-only': isRail }]">{{ item.label }}</span>
          </a>
        </router-link>
      </template>
    </nav>

    <!-- The drawer has its own close button, so the footer toggle is not rendered there -->
    <div v-if="mode !== 'drawer'" class="sidebar-footer">
      <slot name="footer" />
      <button
        ref="toggleEl"
        type="button"
        class="collapse-toggle"
        :aria-expanded="!isRail"
        :aria-label="toggleLabel"
        :title="toggleLabel"
        @click="$emit('toggle')"
      >
        <!-- Chevron points right ("expand") in the rail, left ("collapse") otherwise -->
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"
             stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"
             :style="{ transform: isRail ? 'rotate(180deg)' : 'none' }">
          <path d="M15 18l-6-6 6-6" />
        </svg>
        <span v-if="!isRail">{{ toggleLabel }}</span>
      </button>
    </div>
  </aside>
</template>

<script>
import { computed, ref, watch, nextTick } from 'vue'
import { ICONS } from './sidebarIcons'

export default {
  name: 'AppSidebar',
  props: {
    items: { type: Array, required: true },
    mode: {
      type: String,
      default: 'inline',
      validator: (v) => ['inline', 'rail', 'overlay', 'drawer'].includes(v)
    },
    open: { type: Boolean, default: false },
    brandName: { type: String, required: true },
    brandSubtitle: { type: String, default: '' },
    toggleLabel: { type: String, default: 'Collapse' },
    closeLabel: { type: String, default: 'Close' }
  },
  emits: ['toggle', 'close'],
  setup(props, { emit, expose }) {
    const sidebarEl = ref(null)
    const toggleEl = ref(null)
    const brandInitial = computed(() => props.brandName.trim().charAt(0).toUpperCase())
    const isRail = computed(() => props.mode === 'rail')
    const showBackdrop = computed(() =>
      props.mode === 'overlay' || (props.mode === 'drawer' && props.open)
    )

    // Preserve config order while bucketing consecutive items by section.
    const groupedItems = computed(() => {
      const groups = []
      for (const item of props.items) {
        const last = groups[groups.length - 1]
        if (last && last.section === (item.section || null)) last.items.push(item)
        else groups.push({ section: item.section || null, items: [item] })
      }
      return groups
    })

    // When the mobile drawer opens, move focus into it so keyboard users land in the nav.
    // (The compact overlay is opened from the footer toggle, which stays focused inside it.)
    watch(() => props.open, async (isOpen) => {
      if (!isOpen || props.mode !== 'drawer') return
      await nextTick()
      const target = sidebarEl.value?.querySelector('.nav-item.active') ||
        sidebarEl.value?.querySelector('.nav-item')
      target?.focus()
    })

    // Tabbing out of the overlay counts as an "outside" interaction and dismisses it.
    // relatedTarget is null for clicks on non-focusable areas (e.g. the backdrop); those are
    // handled by the backdrop's own click so focus can be returned to the toggle.
    const onFocusOut = (e) => {
      if (props.mode !== 'overlay') return
      const next = e.relatedTarget
      if (next && !sidebarEl.value?.contains(next)) emit('close', { restoreFocus: false })
    }

    const focusToggle = () => toggleEl.value?.focus()
    expose({ focusToggle })

    return { ICONS, sidebarEl, toggleEl, brandInitial, isRail, showBackdrop, groupedItems, onFocusOut }
  }
}
</script>

<style scoped>
.sidebar {
  position: sticky;
  top: 0;
  height: 100vh;
  width: var(--sidebar-width);
  display: flex;
  flex-direction: column;
  background: var(--sidebar-bg);
  color: var(--sidebar-text);
  border-right: 1px solid var(--sidebar-border);
  transition: width var(--transition-base);
  /* Above the sticky topbar (30) and FilterBar (20), below modals (1000+) */
  z-index: 40;
}
.sidebar.rail { width: var(--sidebar-width-collapsed); }

.sidebar-header {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: var(--topbar-height);
  padding: 0 var(--space-5);
  border-bottom: 1px solid var(--sidebar-border);
  flex: none;
}
.rail .sidebar-header { justify-content: center; padding: 0; }
.brand-mark {
  flex: none;
  width: 32px; height: 32px;
  display: grid; place-items: center;
  border-radius: var(--radius-md);
  background: var(--color-primary-500);
  color: var(--color-text-inverse);
  font-weight: var(--weight-bold);
}
.brand-text { display: flex; flex-direction: column; min-width: 0; flex: 1; line-height: var(--leading-tight); }
.brand-name { color: var(--sidebar-active-text); font-weight: var(--weight-semibold); font-size: var(--text-base); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.brand-subtitle { margin-top: 2px; color: var(--sidebar-text-muted); font-size: var(--text-xs); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.drawer-close {
  display: grid;
  flex: none;
  width: 32px; height: 32px;
  place-items: center;
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--sidebar-text);
  cursor: pointer;
}
.drawer-close:hover { background: var(--sidebar-hover-bg); color: var(--sidebar-active-text); }
.drawer-close svg { width: 18px; height: 18px; }

.sidebar-nav {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-4) var(--space-3);
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}
.nav-section {
  margin: var(--space-4) var(--space-3) var(--space-2);
  font-size: var(--text-xs);
  font-weight: var(--weight-semibold);
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--sidebar-text-muted);
}
.nav-section:first-child { margin-top: 0; }
.nav-divider {
  height: 1px;
  margin: var(--space-2) var(--space-2);
  background: var(--sidebar-border);
}
.nav-divider:first-child { display: none; }

.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: 40px;
  padding: 0 var(--space-3);
  border-radius: var(--radius-md);
  color: var(--sidebar-text);
  text-decoration: none;
  font-size: var(--text-base);
  font-weight: var(--weight-medium);
  transition: background var(--transition-fast), color var(--transition-fast);
}
.nav-item:hover { background: var(--sidebar-hover-bg); color: var(--sidebar-active-text); }
.nav-item.active { background: var(--sidebar-active-bg); color: var(--sidebar-active-text); }
.nav-item.active::before {
  content: "";
  position: absolute;
  left: calc(-1 * var(--space-3));
  top: 8px; bottom: 8px;
  width: 3px;
  border-radius: 0 var(--radius-sm) var(--radius-sm) 0;
  background: var(--sidebar-active-indicator);
}
.nav-item:focus-visible { border-radius: var(--radius-md); }
.rail .nav-item { justify-content: center; padding: 0; }
.nav-icon { flex: none; width: 20px; height: 20px; }
.nav-label { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.sidebar-footer {
  padding: var(--space-3);
  border-top: 1px solid var(--sidebar-border);
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
}
.collapse-toggle {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: 36px;
  padding: 0 var(--space-3);
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--sidebar-text-muted);
  font: inherit;
  font-size: var(--text-sm);
  cursor: pointer;
}
.collapse-toggle:hover { background: var(--sidebar-hover-bg); color: var(--sidebar-active-text); }
.collapse-toggle svg { flex: none; width: 18px; height: 18px; transition: transform var(--transition-base); }
.collapse-toggle span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rail .collapse-toggle { justify-content: center; padding: 0; }

.sr-only {
  position: absolute;
  width: 1px; height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
  white-space: nowrap;
}

/* ---- Backdrops (fixed, so they don't affect the grid) ---- */
.sidebar-backdrop {
  position: fixed; inset: 0;
  background: rgba(15, 23, 42, 0.45);
  z-index: 39;
}
/* Compact overlay: lighter scrim, since the rail and page stay meaningful behind it */
.sidebar-backdrop.light { background: rgba(15, 23, 42, 0.18); }

/* ---- Compact tier: temporarily expanded overlay ----
   Fixed so it floats over content without reflowing the main column; App keeps the grid
   column at --sidebar-width-collapsed meanwhile. Width animates from the rail's 72px. */
.sidebar.mode-overlay {
  position: fixed;
  left: 0; top: 0;
  box-shadow: var(--shadow-lg);
}

/* ---- Mobile tier: off-canvas drawer ---- */
.sidebar.mode-drawer {
  position: fixed;
  left: 0; top: 0;
  transform: translateX(-100%);
  /* visibility keeps the off-screen drawer out of the tab order; it flips after the slide-out */
  visibility: hidden;
  transition: transform var(--transition-base), visibility 0s linear var(--transition-base);
  box-shadow: var(--shadow-lg);
}
.sidebar.mode-drawer.open {
  transform: translateX(0);
  visibility: visible;
  transition: transform var(--transition-base), visibility 0s;
}
</style>

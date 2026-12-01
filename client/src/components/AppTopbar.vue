<!--
  AppTopbar - sticky bar at the top of the main column.
  Shows a small "Section / Page" breadcrumb (views render their own <h2> title, so the
  topbar intentionally doesn't repeat it at equal weight), a hamburger in the mobile tier
  (< 768px, when App passes show-menu-button),
  and a default slot for right-side actions (language switcher, profile menu).
  Exposes focusMenuButton() so the parent can return focus after closing the drawer.
-->
<template>
  <header class="topbar">
    <button
      v-if="showMenuButton"
      ref="menuButton"
      type="button"
      class="icon-btn menu-toggle"
      :aria-label="menuLabel"
      :aria-expanded="menuOpen"
      :title="menuLabel"
      @click="$emit('open-menu')"
    >
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75"
           stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" v-html="ICONS.menu" />
    </button>

    <nav v-if="pageLabel" class="breadcrumb" aria-label="Breadcrumb">
      <span v-if="sectionLabel" class="breadcrumb-section">{{ sectionLabel }}</span>
      <span v-if="sectionLabel" class="breadcrumb-sep" aria-hidden="true">/</span>
      <span class="breadcrumb-page" aria-current="page">{{ pageLabel }}</span>
    </nav>

    <div class="topbar-actions">
      <slot />
    </div>
  </header>
</template>

<script>
import { ref } from 'vue'
import { ICONS } from './sidebarIcons'

export default {
  name: 'AppTopbar',
  props: {
    sectionLabel: { type: String, default: '' },
    pageLabel: { type: String, default: '' },
    menuLabel: { type: String, default: 'Open menu' },
    menuOpen: { type: Boolean, default: false },
    // Only the mobile tier uses the drawer; compact/desktop always show the sidebar or rail
    showMenuButton: { type: Boolean, default: false }
  },
  emits: ['open-menu'],
  setup(props, { expose }) {
    const menuButton = ref(null)
    const focusMenuButton = () => menuButton.value?.focus()
    expose({ focusMenuButton })
    return { ICONS, menuButton }
  }
}
</script>

<style scoped>
/* No overflow clipping here: the language/profile dropdowns hang below the bar.
   z-index 30 keeps those dropdowns above the sticky FilterBar (20) but below the sidebar (40). */
.topbar {
  position: sticky;
  top: 0;
  z-index: 30;
  display: flex;
  align-items: center;
  gap: var(--space-4);
  height: var(--topbar-height);
  padding: 0 var(--space-8);
  background: rgba(255, 255, 255, 0.85);
  backdrop-filter: saturate(180%) blur(8px);
  -webkit-backdrop-filter: saturate(180%) blur(8px);
  border-bottom: 1px solid var(--color-border);
}

.menu-toggle { flex: none; }
.menu-toggle svg { width: 20px; height: 20px; }

.breadcrumb {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  min-width: 0;
  font-size: var(--text-sm);
  white-space: nowrap;
}
.breadcrumb-section { color: var(--color-text-muted); }
.breadcrumb-sep { color: var(--color-border-strong); }
.breadcrumb-page {
  color: var(--color-text);
  font-weight: var(--weight-semibold);
  overflow: hidden;
  text-overflow: ellipsis;
}

.topbar-actions {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: var(--space-3);
}

/* Compact tier (768-1279px, see useBreakpoint.js): match the tighter content padding */
@media (max-width: 1279px) {
  .topbar { padding: 0 var(--space-6); }
}
/* Mobile tier */
@media (max-width: 767px) {
  .topbar { padding: 0 var(--space-4); gap: var(--space-3); }
}

/* On phones the section crumb is dropped to leave room for the action widgets */
@media (max-width: 640px) {
  .breadcrumb-section, .breadcrumb-sep { display: none; }
  .topbar-actions { gap: var(--space-2); }
  /* Avatar alone identifies the user on phones; the name would wrap and crowd the crumb */
  .topbar-actions :deep(.profile-name) { display: none; }
}
</style>

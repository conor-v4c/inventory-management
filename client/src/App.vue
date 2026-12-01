<template>
  <div :class="['app-shell', `shell-${shellLayout}`]">
    <AppSidebar
      ref="sidebar"
      :items="navItems"
      :mode="sidebarMode"
      :open="drawerOpen"
      :brand-name="t('nav.companyName')"
      :brand-subtitle="t('nav.subtitle')"
      :toggle-label="sidebarMode === 'rail' ? t('nav.expand') : t('nav.collapse')"
      :close-label="t('nav.closeMenu')"
      @toggle="onSidebarToggle"
      @close="onSidebarClose"
    />

    <div class="main-column">
      <AppTopbar
        ref="topbar"
        :section-label="currentNavItem ? currentNavItem.section : ''"
        :page-label="currentNavItem ? currentNavItem.label : ''"
        :menu-label="t('nav.openMenu')"
        :menu-open="drawerOpen"
        :show-menu-button="tier === 'mobile'"
        @open-menu="drawerOpen = true"
      >
        <LanguageSwitcher />
        <ProfileMenu
          @show-profile-details="showProfileDetails = true"
          @show-tasks="showTasks = true"
        />
      </AppTopbar>

      <!-- Only routes flagged with meta.showFilters (see main.js) consume the global filters -->
      <FilterBar v-if="showFilters" />

      <main class="content">
        <div class="content-inner">
          <router-view />
        </div>
      </main>
    </div>

    <ProfileDetailsModal
      :is-open="showProfileDetails"
      @close="showProfileDetails = false"
    />

    <TasksModal
      :is-open="showTasks"
      :tasks="tasks"
      @close="showTasks = false"
      @add-task="addTask"
      @delete-task="deleteTask"
      @toggle-task="toggleTask"
    />
  </div>
</template>

<script>
import { ref, onMounted, onBeforeUnmount, computed, watch } from 'vue'
import { useBreakpoint } from './composables/useBreakpoint'
import { useRoute } from 'vue-router'
import { api } from './api'
import { useAuth } from './composables/useAuth'
import { useI18n } from './composables/useI18n'
import FilterBar from './components/FilterBar.vue'
import ProfileMenu from './components/ProfileMenu.vue'
import ProfileDetailsModal from './components/ProfileDetailsModal.vue'
import TasksModal from './components/TasksModal.vue'
import LanguageSwitcher from './components/LanguageSwitcher.vue'
import AppSidebar from './components/AppSidebar.vue'
import AppTopbar from './components/AppTopbar.vue'

export default {
  name: 'App',
  components: {
    FilterBar,
    ProfileMenu,
    ProfileDetailsModal,
    TasksModal,
    LanguageSwitcher,
    AppSidebar,
    AppTopbar
  },
  setup() {
    const { currentUser } = useAuth()
    const { t } = useI18n()
    const showProfileDetails = ref(false)
    const showTasks = ref(false)
    const apiTasks = ref([])
    const route = useRoute()

    // ---- App shell: sidebar navigation ----

    // Single source of truth for the sidebar; array order = display order.
    // Section labels are translated strings, so consecutive items group under one heading.
    const navItems = computed(() => {
      const overview = t('nav.sections.overview')
      const operations = t('nav.sections.operations')
      const analytics = t('nav.sections.analytics')
      return [
        { to: '/', label: t('nav.overview'), icon: 'dashboard', section: overview },
        { to: '/inventory', label: t('nav.inventory'), icon: 'inventory', section: operations },
        { to: '/orders', label: t('nav.orders'), icon: 'orders', section: operations },
        { to: '/demand', label: t('nav.demandForecast'), icon: 'trend', section: operations },
        { to: '/restocking', label: t('nav.restocking'), icon: 'restock', section: operations },
        { to: '/spending', label: t('nav.finance'), icon: 'finance', section: analytics },
        { to: '/reports', label: t('nav.reports'), icon: 'reports', section: analytics }
      ]
    })
    // Drives the topbar breadcrumb ("Section / Page")
    const currentNavItem = computed(() =>
      navItems.value.find(item => item.to === route.path) || null
    )
    const showFilters = computed(() => route.meta.showFilters === true)

    // Responsive tier: 'desktop' (>= 1280) | 'compact' (768-1279) | 'mobile' (< 768)
    const { tier } = useBreakpoint()

    // Desktop-only preference: full sidebar vs icon rail. Persisted so it survives reloads,
    // and deliberately untouched by the compact overlay / mobile drawer.
    const COLLAPSE_KEY = 'ui.sidebarCollapsed'
    const collapsed = ref(localStorage.getItem(COLLAPSE_KEY) === '1')
    const toggleCollapse = () => {
      collapsed.value = !collapsed.value
      localStorage.setItem(COLLAPSE_KEY, collapsed.value ? '1' : '0')
    }

    // Transient, non-persisted UI state; each only applies in its own tier
    const overlayOpen = ref(false) // compact: full sidebar floating over the rail
    const drawerOpen = ref(false)  // mobile: off-canvas drawer

    // How AppSidebar renders itself (see its header comment for the four modes)
    const sidebarMode = computed(() => {
      if (tier.value === 'mobile') return 'drawer'
      if (tier.value === 'compact') return overlayOpen.value ? 'overlay' : 'rail'
      return collapsed.value ? 'rail' : 'inline'
    })
    // Width of the grid's sidebar column. Compact stays 'rail' even while the overlay is open,
    // because the overlay is position: fixed and must not reflow the main column.
    const shellLayout = computed(() => {
      if (tier.value === 'mobile') return 'mobile'
      if (tier.value === 'compact') return 'rail'
      return collapsed.value ? 'rail' : 'full'
    })

    const topbar = ref(null)
    const sidebar = ref(null)

    // restoreFocus: return focus to the control that opened the panel (hamburger / footer
    // toggle) so keyboard users aren't stranded. Skipped when focus is already moving
    // elsewhere (route change, tabbing out of the overlay, tier change).
    const closeDrawer = ({ restoreFocus = true } = {}) => {
      if (!drawerOpen.value) return
      drawerOpen.value = false
      if (restoreFocus) topbar.value?.focusMenuButton()
    }
    const closeOverlay = ({ restoreFocus = true } = {}) => {
      if (!overlayOpen.value) return
      overlayOpen.value = false
      if (restoreFocus) sidebar.value?.focusToggle()
    }
    // Sidebar 'close' comes from the backdrop, the drawer's X, or focus leaving the overlay
    const onSidebarClose = (opts) => {
      if (tier.value === 'mobile') closeDrawer(opts)
      else closeOverlay(opts)
    }
    // Footer toggle: persistent collapse on desktop, temporary overlay on compact.
    // (It isn't rendered in the mobile drawer.)
    const onSidebarToggle = () => {
      if (tier.value === 'desktop') toggleCollapse()
      else if (overlayOpen.value) closeOverlay()
      else overlayOpen.value = true
    }

    // Navigating dismisses the overlay/drawer; focus stays with the new page, not the toggle.
    watch(() => route.fullPath, () => {
      closeDrawer({ restoreFocus: false })
      closeOverlay({ restoreFocus: false })
    })
    // Crossing into another tier resets transient panels so they don't reappear later
    watch(tier, () => {
      closeDrawer({ restoreFocus: false })
      closeOverlay({ restoreFocus: false })
    })

    // Single global Esc handler for both panels (AppSidebar deliberately has none, so a
    // keypress inside the sidebar isn't handled twice). Only one panel can be open per tier.
    // Skipped if something else (e.g. an open modal) already handled the key.
    const onKeydown = (e) => {
      if (e.key !== 'Escape' || e.defaultPrevented) return
      if (drawerOpen.value) closeDrawer()
      else if (overlayOpen.value) closeOverlay()
    }
    window.addEventListener('keydown', onKeydown)
    onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))

    // Merge mock tasks from currentUser with API tasks
    const tasks = computed(() => {
      return [...currentUser.value.tasks, ...apiTasks.value]
    })

    const loadTasks = async () => {
      try {
        apiTasks.value = await api.getTasks()
      } catch (err) {
        console.error('Failed to load tasks:', err)
      }
    }

    const addTask = async (taskData) => {
      try {
        const newTask = await api.createTask(taskData)
        // Add new task to the beginning of the array
        apiTasks.value.unshift(newTask)
      } catch (err) {
        console.error('Failed to add task:', err)
      }
    }

    const deleteTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const isMockTask = currentUser.value.tasks.some(t => t.id === taskId)

        if (isMockTask) {
          // Remove from mock tasks
          const index = currentUser.value.tasks.findIndex(t => t.id === taskId)
          if (index !== -1) {
            currentUser.value.tasks.splice(index, 1)
          }
        } else {
          // Remove from API tasks
          await api.deleteTask(taskId)
          apiTasks.value = apiTasks.value.filter(t => t.id !== taskId)
        }
      } catch (err) {
        console.error('Failed to delete task:', err)
      }
    }

    const toggleTask = async (taskId) => {
      try {
        // Check if it's a mock task (from currentUser)
        const mockTask = currentUser.value.tasks.find(t => t.id === taskId)

        if (mockTask) {
          // Toggle mock task status
          mockTask.status = mockTask.status === 'pending' ? 'completed' : 'pending'
        } else {
          // Toggle API task
          const updatedTask = await api.toggleTask(taskId)
          const index = apiTasks.value.findIndex(t => t.id === taskId)
          if (index !== -1) {
            apiTasks.value[index] = updatedTask
          }
        }
      } catch (err) {
        console.error('Failed to toggle task:', err)
      }
    }

    onMounted(loadTasks)

    return {
      t,
      navItems,
      currentNavItem,
      showFilters,
      tier,
      sidebarMode,
      shellLayout,
      drawerOpen,
      topbar,
      sidebar,
      onSidebarToggle,
      onSidebarClose,
      showProfileDetails,
      showTasks,
      tasks,
      addTask,
      deleteTask,
      toggleTask
    }
  }
}
</script>


<style>
/*
 * Global shell + shared component styles. Base reset, body, and design tokens live in
 * src/styles/tokens.css (imported once in main.js). Class names below are used across
 * views, so keep them stable.
 */

/* ---- App shell ---- */
/* Column widths are driven by the shell-* class (from the JS tier in App.vue), not media
   queries, so the grid always agrees with the sidebar's mode. */
.app-shell {
  display: grid;
  grid-template-columns: var(--sidebar-width) minmax(0, 1fr);
  min-height: 100vh;
  background: var(--color-bg);
}
.app-shell.shell-rail { grid-template-columns: var(--sidebar-width-collapsed) minmax(0, 1fr); }
.app-shell.shell-mobile { grid-template-columns: minmax(0, 1fr); }
/* min-width: 0 lets wide tables scroll instead of blowing out the grid column.
   Explicit column: when the sidebar is position: fixed (overlay/drawer) it leaves the grid
   flow, and auto-placement would otherwise drop the main column into the sidebar's slot. */
.main-column { grid-column: 2; display: flex; flex-direction: column; min-width: 0; }
.shell-mobile .main-column { grid-column: 1; }

.content { flex: 1; padding: var(--space-8); }
.content-inner { max-width: var(--content-max-width); margin: 0 auto; }

/* Compact tier (768-1279px; keep in sync with useBreakpoint.js) */
@media (max-width: 1279px) {
  .content { padding: var(--space-6); }
}
/* Mobile tier */
@media (max-width: 767px) {
  .content { padding: var(--space-6) var(--space-4); }
}

/* ---- Shared icon button (topbar hamburger) ---- */
.icon-btn {
  display: inline-grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border: 0;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--color-text-secondary);
  cursor: pointer;
}
.icon-btn:hover { background: var(--color-surface-muted); color: var(--color-text); }

/* ---- Page header ---- */
.page-header { margin-bottom: var(--space-6); }
.page-header h2 {
  margin: 0 0 var(--space-1);
  font-size: var(--text-2xl);
  font-weight: var(--weight-semibold);
  color: var(--color-text);
  letter-spacing: -0.01em;
  line-height: var(--leading-tight);
}
.page-header p { margin: 0; color: var(--color-text-muted); font-size: var(--text-base); }

/* ---- Stat / KPI cards ---- */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--space-4);
  margin-bottom: var(--space-6);
}
.stat-card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  padding: var(--space-5);
  box-shadow: var(--shadow-xs);
  transition: border-color var(--transition-fast), box-shadow var(--transition-fast);
}
.stat-card:hover { border-color: var(--color-border-strong); box-shadow: var(--shadow-sm); }
.stat-label {
  font-size: var(--text-sm);
  font-weight: var(--weight-medium);
  color: var(--color-text-muted);
}
.stat-value {
  margin-top: var(--space-2);
  font-size: var(--text-2xl);
  font-weight: var(--weight-semibold);
  color: var(--color-text);
  letter-spacing: -0.01em;
  line-height: var(--leading-tight);
  font-variant-numeric: tabular-nums;
}
/* Views rely on these modifiers to color the value by status */
.stat-card.success .stat-value { color: var(--color-success); }
.stat-card.info .stat-value { color: var(--color-info); }
.stat-card.warning .stat-value { color: var(--color-warning); }
.stat-card.danger .stat-value { color: var(--color-danger); }

/* ---- Cards ---- */
.card {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-xs);
  padding: var(--space-6);
  margin-bottom: var(--space-6);
}
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  margin-bottom: var(--space-4);
}
.card-title {
  margin: 0;
  font-size: var(--text-md);
  font-weight: var(--weight-semibold);
  color: var(--color-text);
}

/* ---- Tables ---- */
.table-container {
  overflow: auto;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
}
table { width: 100%; border-collapse: collapse; font-size: var(--text-base); }
thead th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: var(--color-surface-muted);
  color: var(--color-text-muted);
  font-size: var(--text-xs);
  font-weight: var(--weight-semibold);
  text-transform: uppercase;
  letter-spacing: 0.04em;
  text-align: left;
  /* 12px horizontal padding: several views (e.g. Orders) use fixed column widths sized for it */
  padding: var(--space-3);
  border-bottom: 1px solid var(--color-border);
}
tbody td {
  padding: var(--space-3);
  border-bottom: 1px solid var(--color-border);
  color: var(--color-text-secondary);
  vertical-align: middle;
}
tbody tr:last-child td { border-bottom: 0; }
tbody tr { transition: background-color var(--transition-fast); }
tbody tr:hover { background: var(--color-surface-muted); }
td.num, th.num, .col-value { text-align: right; font-variant-numeric: tabular-nums; }

/* ---- Badges ---- */
.badge {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 var(--space-2);
  border-radius: var(--radius-full);
  font-size: var(--text-xs);
  font-weight: var(--weight-semibold);
  white-space: nowrap;
  text-transform: capitalize;
}
.badge.success, .badge.increasing { background: var(--color-success-bg); color: var(--color-success); }
.badge.info, .badge.low { background: var(--color-info-bg); color: var(--color-info); }
.badge.warning, .badge.medium { background: var(--color-warning-bg); color: var(--color-warning); }
.badge.danger, .badge.high, .badge.decreasing { background: var(--color-danger-bg); color: var(--color-danger); }
.badge.stable { background: var(--color-surface-muted); color: var(--color-text-secondary); }

/* ---- Loading / error ---- */
.loading {
  padding: var(--space-12) var(--space-6);
  text-align: center;
  color: var(--color-text-muted);
}
.error {
  margin: var(--space-4) 0;
  padding: var(--space-4) var(--space-5);
  border-radius: var(--radius-md);
  background: var(--color-danger-bg);
  color: var(--color-danger);
  border: 1px solid #fecaca;
}
</style>

import { ref, computed, onScopeDispose } from 'vue'

/*
 * Responsive layout tiers for the app shell.
 *   desktop  >= 1280px   full sidebar, user can collapse it to the icon rail (persisted)
 *   compact  768-1279px  icon rail by default; the full sidebar opens as a temporary overlay
 *   mobile   < 768px     off-canvas drawer behind a hamburger
 *
 * CSS media queries can't read custom properties, so any stylesheet that needs a tier-specific
 * rule hard-codes these same values (max-width: 1279px / 767px). Keep them in sync with
 * BREAKPOINTS below and the comment in src/styles/tokens.css.
 */
export const BREAKPOINTS = { compact: 768, desktop: 1280 }

/*
 * Not a module singleton: each caller gets its own matchMedia listeners, removed when the
 * calling component's effect scope is disposed (i.e. on unmount). Only App.vue uses it today.
 */
export function useBreakpoint() {
  const desktopQuery = window.matchMedia(`(min-width: ${BREAKPOINTS.desktop}px)`)
  const compactQuery = window.matchMedia(`(min-width: ${BREAKPOINTS.compact}px)`)

  const isDesktop = ref(desktopQuery.matches)
  const isCompactOrWider = ref(compactQuery.matches)

  const onDesktopChange = (e) => { isDesktop.value = e.matches }
  const onCompactChange = (e) => { isCompactOrWider.value = e.matches }
  desktopQuery.addEventListener('change', onDesktopChange)
  compactQuery.addEventListener('change', onCompactChange)
  onScopeDispose(() => {
    desktopQuery.removeEventListener('change', onDesktopChange)
    compactQuery.removeEventListener('change', onCompactChange)
  })

  /** @type {import('vue').ComputedRef<'desktop' | 'compact' | 'mobile'>} */
  const tier = computed(() => {
    if (isDesktop.value) return 'desktop'
    return isCompactOrWider.value ? 'compact' : 'mobile'
  })

  return { tier }
}

<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="initialLoading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="loadError" class="error">{{ loadError }}</div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-row">
          <label for="restock-budget" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ formatMoney(budget) }}</span>
        </div>
        <input
          id="restock-budget"
          v-model.number="budget"
          type="range"
          class="budget-slider"
          min="0"
          :max="sliderMax"
          :step="BUDGET_STEP"
        />
        <div class="budget-scale">
          <span>{{ formatMoney(0) }}</span>
          <span>{{ formatMoney(sliderMax) }}</span>
        </div>
        <p class="budget-hint">{{ t('restocking.budgetHint') }}</p>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ formatMoney(budget) }}</div>
        </div>
        <div :class="['stat-card', isOverBudget ? 'danger' : '']">
          <div class="stat-label">{{ t('restocking.selectedTotal') }}</div>
          <div class="stat-value">{{ formatMoney(selectedTotal) }}</div>
        </div>
        <div :class="['stat-card', isOverBudget ? 'danger' : 'success']">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ formatMoney(remaining) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
          <div class="stat-value">{{ selectedLines.length }}</div>
        </div>
      </div>

      <div v-if="submittedOrder" class="success-panel">
        <div class="success-title">{{ t('restocking.success.title') }}</div>
        <div class="success-grid">
          <div>
            <div class="success-label">{{ t('restocking.success.orderNumber') }}</div>
            <div class="success-value">{{ submittedOrder.order_number }}</div>
          </div>
          <div>
            <div class="success-label">{{ t('restocking.success.total') }}</div>
            <div class="success-value">{{ formatMoney(submittedOrder.total_cost) }}</div>
          </div>
          <div>
            <div class="success-label">{{ t('restocking.success.leadTime') }}</div>
            <div class="success-value">{{ t('restocking.leadTimeDays', { days: submittedOrder.lead_time_days }) }}</div>
          </div>
          <div>
            <div class="success-label">{{ t('restocking.success.expectedDelivery') }}</div>
            <div class="success-value">{{ formatDate(submittedOrder.expected_delivery) }}</div>
          </div>
        </div>
        <router-link to="/orders" class="success-link">{{ t('restocking.success.viewInOrders') }}</router-link>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">
            {{ t('restocking.recommendations') }} ({{ editableLines.length }})
            <span v-if="updating" class="updating">{{ t('restocking.updating') }}</span>
          </h3>
          <button
            type="button"
            class="place-order-btn"
            :disabled="!canPlaceOrder"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="isOverBudget" class="over-budget-warning" role="alert">
          {{ t('restocking.overBudget', { amount: formatMoney(selectedTotal - budget) }) }}
        </div>
        <div v-if="submitError" class="error">{{ submitError }}</div>

        <div v-if="editableLines.length === 0" class="empty-state">
          {{ t('restocking.empty') }}
        </div>
        <div v-else class="table-container">
          <table class="restock-table">
            <thead>
              <tr>
                <th class="col-select">{{ t('restocking.table.select') }}</th>
                <th>{{ t('restocking.table.item') }}</th>
                <th class="col-trend">{{ t('restocking.table.trend') }}</th>
                <th class="col-num">{{ t('restocking.table.forecast') }}</th>
                <th class="col-num">{{ t('restocking.table.unitCost') }}</th>
                <th class="col-qty">{{ t('restocking.table.quantity') }}</th>
                <th class="col-num">{{ t('restocking.table.lineTotal') }}</th>
                <th class="col-num">{{ t('restocking.table.leadTime') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="line in editableLines"
                :key="line.sku"
                :class="{ 'row-deselected': !line.selected }"
              >
                <td class="col-select">
                  <input
                    v-model="line.selected"
                    type="checkbox"
                    :aria-label="`${t('restocking.table.select')} ${line.sku}`"
                  />
                </td>
                <td>
                  <div class="item-name">{{ translateProductName(line.name) }}</div>
                  <div class="item-sku">{{ line.sku }}</div>
                </td>
                <td class="col-trend">
                  <span :class="['badge', getTrendClass(line.trend)]">{{ t(`trends.${line.trend}`) }}</span>
                </td>
                <td class="col-num">{{ line.forecasted_demand.toLocaleString() }}</td>
                <td class="col-num">{{ formatMoneyPrecise(line.unit_cost) }}</td>
                <td class="col-qty">
                  <input
                    v-model.number="line.quantity"
                    type="number"
                    class="qty-input"
                    min="1"
                    step="1"
                    :disabled="!line.selected"
                    @change="normalizeQuantity(line)"
                  />
                </td>
                <td class="col-num"><strong>{{ formatMoneyPrecise(getLineTotal(line)) }}</strong></td>
                <td class="col-num">{{ t('restocking.leadTimeDays', { days: line.lead_time_days }) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, watch, onMounted, onBeforeUnmount } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrency, formatCurrencyWithDecimals } from '../utils/currency'

const BUDGET_STEP = 1000
const DEBOUNCE_MS = 250

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale, translateProductName } = useI18n()

    // Budget is always held in USD; only the display is converted to the locale currency
    const budget = ref(null)
    const maxBudget = ref(0)
    const editableLines = ref([])

    const initialLoading = ref(true)
    const updating = ref(false)
    const loadError = ref(null)
    const submitting = ref(false)
    const submitError = ref(null)
    const submittedOrder = ref(null)

    // Round the slider max up to the next whole step so the full forecast is always reachable
    const sliderMax = computed(() => Math.ceil(maxBudget.value / BUDGET_STEP) * BUDGET_STEP)

    const formatMoney = (amount) => formatCurrency(amount || 0, currentCurrency.value)
    const formatMoneyPrecise = (amount) => formatCurrencyWithDecimals(amount || 0, currentCurrency.value, 2)

    // An empty / invalid quantity input counts as 0 so totals never become NaN while typing
    const getValidQuantity = (line) => {
      const qty = Number(line.quantity)
      return Number.isFinite(qty) && qty > 0 ? Math.floor(qty) : 0
    }

    // Round to cents to avoid floating point noise (e.g. 0.1 + 0.2) in totals and comparisons
    const roundCents = (value) => Math.round(value * 100) / 100

    const getLineTotal = (line) => roundCents(line.unit_cost * getValidQuantity(line))

    const selectedLines = computed(() =>
      editableLines.value.filter(line => line.selected && getValidQuantity(line) > 0)
    )

    const selectedTotal = computed(() =>
      roundCents(selectedLines.value.reduce((sum, line) => sum + getLineTotal(line), 0))
    )

    const remaining = computed(() => roundCents((budget.value || 0) - selectedTotal.value))
    const isOverBudget = computed(() => selectedTotal.value > (budget.value || 0))

    const canPlaceOrder = computed(() =>
      selectedLines.value.length > 0 && !isOverBudget.value && !submitting.value && !updating.value
    )

    // Clamp edited quantities back to a positive integer once the user leaves the field
    const normalizeQuantity = (line) => {
      const qty = getValidQuantity(line)
      line.quantity = qty >= 1 ? qty : 1
    }

    const getTrendClass = (trend) => {
      const trendMap = {
        increasing: 'success',
        stable: 'info',
        decreasing: 'warning'
      }
      return trendMap[trend] || 'info'
    }

    const formatDate = (dateString) => {
      const date = new Date(dateString)
      if (isNaN(date.getTime())) return '-'
      const locale = currentLocale.value === 'ja' ? 'ja-JP' : 'en-US'
      return date.toLocaleDateString(locale, { year: 'numeric', month: 'short', day: 'numeric' })
    }

    // Each request gets an increasing id; responses from anything but the latest request
    // are discarded so a slow, older response can't overwrite a newer slider position.
    let latestRequestId = 0

    const fetchRecommendations = async (amount) => {
      const requestId = ++latestRequestId
      updating.value = true
      try {
        const data = await api.getRestockRecommendations(amount)
        if (requestId !== latestRequestId) return
        maxBudget.value = data.max_budget
        // New recommendations replace any user edits (selection / quantities)
        editableLines.value = data.lines.map(line => ({ ...line, selected: true }))
        submitError.value = null
      } catch (err) {
        if (requestId !== latestRequestId) return
        // Drop lines priced for the previous budget so they can't be ordered by mistake
        editableLines.value = []
        submitError.value = t('restocking.loadError') + ': ' + err.message
      } finally {
        if (requestId === latestRequestId) updating.value = false
      }
    }

    let debounceTimer = null

    watch(budget, (newBudget, oldBudget) => {
      // The first assignment (null -> default) happens in onMounted, which fetches directly
      if (oldBudget === null) return
      submittedOrder.value = null
      clearTimeout(debounceTimer)
      // Mark as updating immediately so Place Order can't submit stale lines during the debounce
      updating.value = true
      debounceTimer = setTimeout(() => fetchRecommendations(newBudget), DEBOUNCE_MS)
    })

    const placeOrder = async () => {
      if (!canPlaceOrder.value) return
      submitting.value = true
      submitError.value = null
      try {
        submittedOrder.value = await api.createRestockOrder({
          budget: budget.value,
          lines: selectedLines.value.map(line => ({
            sku: line.sku,
            quantity: getValidQuantity(line)
          }))
        })
      } catch (err) {
        submittedOrder.value = null
        submitError.value = err.response?.data?.detail || `${t('restocking.submitError')}: ${err.message}`
      } finally {
        submitting.value = false
      }
    }

    const init = async () => {
      try {
        initialLoading.value = true
        // Without a budget the API returns the maximum, which defines the slider range
        const maxData = await api.getRestockRecommendations()
        maxBudget.value = maxData.max_budget
        const defaultBudget = Math.round((sliderMax.value * 0.5) / BUDGET_STEP) * BUDGET_STEP
        budget.value = defaultBudget
        await fetchRecommendations(defaultBudget)
      } catch (err) {
        loadError.value = t('restocking.loadError') + ': ' + err.message
      } finally {
        initialLoading.value = false
      }
    }

    onMounted(init)
    onBeforeUnmount(() => clearTimeout(debounceTimer))

    return {
      t,
      BUDGET_STEP,
      budget,
      sliderMax,
      editableLines,
      selectedLines,
      selectedTotal,
      remaining,
      isOverBudget,
      canPlaceOrder,
      initialLoading,
      updating,
      loadError,
      submitting,
      submitError,
      submittedOrder,
      formatMoney,
      formatMoneyPrecise,
      formatDate,
      getLineTotal,
      getTrendClass,
      normalizeQuantity,
      placeOrder,
      translateProductName
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.25rem 1.5rem;
}

.budget-row {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  color: #64748b;
  font-size: 0.875rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #2563eb;
  cursor: pointer;
}

.budget-scale {
  display: flex;
  justify-content: space-between;
  font-size: 0.75rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.budget-hint {
  margin-top: 0.75rem;
  font-size: 0.813rem;
  color: #64748b;
}

.updating {
  margin-left: 0.5rem;
  font-size: 0.813rem;
  font-weight: 500;
  color: #64748b;
}

.place-order-btn {
  padding: 0.625rem 1.25rem;
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 8px;
  font-weight: 600;
  font-size: 0.875rem;
  font-family: inherit;
  cursor: pointer;
  transition: background 0.15s ease;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.over-budget-warning {
  background: #fff7ed;
  border: 1px solid #fed7aa;
  color: #9a3412;
  padding: 0.75rem 1rem;
  border-radius: 8px;
  margin-bottom: 1rem;
  font-size: 0.875rem;
  font-weight: 500;
}

.empty-state {
  text-align: center;
  padding: 2.5rem 1rem;
  color: #64748b;
  font-size: 0.938rem;
}

.col-select {
  width: 70px;
}

.col-trend {
  width: 130px;
}

.col-num {
  text-align: right;
  white-space: nowrap;
}

.col-qty {
  width: 110px;
  text-align: right;
}

.item-name {
  font-weight: 500;
  color: #0f172a;
}

.item-sku {
  font-size: 0.75rem;
  color: #64748b;
}

.qty-input {
  width: 90px;
  padding: 0.375rem 0.5rem;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  font-size: 0.875rem;
  font-family: inherit;
  text-align: right;
  color: #0f172a;
}

.qty-input:focus {
  outline: none;
  border-color: #2563eb;
}

.qty-input:disabled {
  background: #f8fafc;
  color: #94a3b8;
}

.row-deselected td {
  color: #94a3b8;
}

.row-deselected .item-name {
  color: #94a3b8;
}

.success-panel {
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  border-radius: 10px;
  padding: 1.25rem;
  margin-bottom: 1.25rem;
}

.success-title {
  font-size: 1rem;
  font-weight: 700;
  color: #065f46;
  margin-bottom: 0.75rem;
}

.success-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 1rem;
  margin-bottom: 0.875rem;
}

.success-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
  color: #047857;
}

.success-value {
  font-size: 1rem;
  font-weight: 600;
  color: #0f172a;
  margin-top: 0.25rem;
}

.success-link {
  color: #2563eb;
  font-weight: 600;
  font-size: 0.875rem;
  text-decoration: none;
}

.success-link:hover {
  text-decoration: underline;
}
</style>

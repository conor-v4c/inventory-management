<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" role="dialog" aria-modal="true" :aria-label="title" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">{{ title }}</h3>
            <button class="close-button" :aria-label="t('common.close')" @click="close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <div class="modal-body">
            <div class="item-summary">
              <div>
                <div class="item-name">{{ translateProductName(backlogItem.item_name) }}</div>
                <div class="item-meta">{{ backlogItem.item_sku }} · {{ backlogItem.order_id }}</div>
              </div>
              <div class="shortage">
                <span class="shortage-label">{{ t('purchaseOrder.shortage') }}</span>
                <span class="shortage-value">{{ shortage }} {{ t('purchaseOrder.units') }}</span>
              </div>
            </div>

            <!-- View mode -->
            <template v-if="mode === 'view'">
              <div v-if="loading" class="state">{{ t('common.loading') }}</div>
              <div v-else-if="error" class="state error">{{ error }}</div>
              <div v-else-if="purchaseOrder" class="info-grid">
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.poNumber') }}</div>
                  <div class="info-value mono">{{ purchaseOrder.id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.status') }}</div>
                  <div class="info-value"><span class="badge">{{ purchaseOrder.status }}</span></div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.supplier') }}</div>
                  <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.quantity') }}</div>
                  <div class="info-value">{{ purchaseOrder.quantity }} {{ t('purchaseOrder.units') }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.unitCost') }}</div>
                  <div class="info-value">{{ formatCurrencyWithDecimals(purchaseOrder.unit_cost, currentCurrency, 2) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.total') }}</div>
                  <div class="info-value strong">{{ formatCurrencyWithDecimals(purchaseOrder.quantity * purchaseOrder.unit_cost, currentCurrency, 2) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">{{ t('purchaseOrder.created') }}</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.created_date) }}</div>
                </div>
                <div v-if="purchaseOrder.notes" class="info-item full">
                  <div class="info-label">{{ t('purchaseOrder.notes') }}</div>
                  <div class="info-value">{{ purchaseOrder.notes }}</div>
                </div>
              </div>
            </template>

            <!-- Create mode -->
            <form v-else id="po-form" class="po-form" @submit.prevent="submit">
              <label class="field full">
                <span class="info-label">{{ t('purchaseOrder.supplier') }}</span>
                <input v-model="form.supplier_name" type="text" required :placeholder="t('purchaseOrder.supplierPlaceholder')" />
              </label>
              <label class="field">
                <span class="info-label">{{ t('purchaseOrder.quantity') }}</span>
                <input v-model.number="form.quantity" type="number" min="1" step="1" required />
              </label>
              <label class="field">
                <span class="info-label">{{ t('purchaseOrder.unitCost') }} (USD)</span>
                <input v-model.number="form.unit_cost" type="number" min="0" step="0.01" required />
              </label>
              <label class="field">
                <span class="info-label">{{ t('purchaseOrder.expectedDelivery') }}</span>
                <input v-model="form.expected_delivery_date" type="date" :min="today" required />
              </label>
              <div class="field total">
                <span class="info-label">{{ t('purchaseOrder.total') }}</span>
                <span class="total-value">{{ formatCurrencyWithDecimals(formTotal, currentCurrency, 2) }}</span>
              </div>
              <label class="field full">
                <span class="info-label">{{ t('purchaseOrder.notes') }}</span>
                <textarea v-model="form.notes" rows="2" :placeholder="t('purchaseOrder.notesPlaceholder')"></textarea>
              </label>
              <div v-if="error" class="state error full">{{ error }}</div>
            </form>
          </div>

          <div class="modal-footer">
            <button class="btn-secondary" type="button" @click="close">
              {{ mode === 'create' ? t('common.cancel') : t('common.close') }}
            </button>
            <button v-if="mode === 'create'" class="btn-primary" type="submit" form="po-form" :disabled="submitting">
              {{ submitting ? t('purchaseOrder.submitting') : t('purchaseOrder.submit') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script>
import { ref, computed, watch } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

const DEFAULT_LEAD_DAYS = 14

// Local YYYY-MM-DD. toISOString() would use UTC and can be off by a day.
const toDateInput = (d) => {
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export default {
  name: 'PurchaseOrderModal',
  props: {
    isOpen: { type: Boolean, default: false },
    backlogItem: { type: Object, default: null },
    mode: {
      type: String,
      default: 'create',
      validator: (v) => ['create', 'view'].includes(v)
    }
  },
  emits: ['close', 'po-created'],
  setup(props, { emit }) {
    const { t, currentLocale, currentCurrency, translateProductName } = useI18n()

    const form = ref({})
    const purchaseOrder = ref(null)
    const loading = ref(false)
    const submitting = ref(false)
    const error = ref(null)

    const today = computed(() => toDateInput(new Date()))
    const title = computed(() =>
      t(props.mode === 'create' ? 'purchaseOrder.createTitle' : 'purchaseOrder.viewTitle')
    )
    const shortage = computed(() => {
      if (!props.backlogItem) return 0
      return Math.max(props.backlogItem.quantity_needed - props.backlogItem.quantity_available, 0)
    })
    const formTotal = computed(() => (Number(form.value.quantity) || 0) * (Number(form.value.unit_cost) || 0))

    const resetForm = () => {
      const delivery = new Date()
      delivery.setDate(delivery.getDate() + DEFAULT_LEAD_DAYS)
      form.value = {
        supplier_name: '',
        // Default to ordering exactly the shortfall; the user can raise it.
        quantity: shortage.value || 1,
        unit_cost: null,
        expected_delivery_date: toDateInput(delivery),
        notes: ''
      }
    }

    const loadPurchaseOrder = async () => {
      // Dashboard caches a PO it just created on the row; use it to skip a round trip.
      if (props.backlogItem.purchase_order) {
        purchaseOrder.value = props.backlogItem.purchase_order
        return
      }
      try {
        loading.value = true
        purchaseOrder.value = await api.getPurchaseOrderByBacklogItem(props.backlogItem.id)
      } catch (err) {
        error.value = t('purchaseOrder.loadFailed')
        console.error('Failed to load purchase order:', err)
      } finally {
        loading.value = false
      }
    }

    // Re-initialise every time the dialog opens, for whichever row and mode opened it.
    watch(() => props.isOpen, (open) => {
      if (!open || !props.backlogItem) return
      error.value = null
      purchaseOrder.value = null
      if (props.mode === 'view') {
        loadPurchaseOrder()
      } else {
        resetForm()
      }
    })

    const submit = async () => {
      if (submitting.value) return
      try {
        submitting.value = true
        error.value = null
        const po = await api.createPurchaseOrder({
          backlog_item_id: props.backlogItem.id,
          supplier_name: form.value.supplier_name.trim(),
          quantity: form.value.quantity,
          unit_cost: form.value.unit_cost,
          expected_delivery_date: form.value.expected_delivery_date,
          notes: form.value.notes.trim() || null
        })
        emit('po-created', po)
      } catch (err) {
        error.value = err.response?.data?.detail && typeof err.response.data.detail === 'string'
          ? err.response.data.detail
          : t('purchaseOrder.createFailed')
        console.error('Failed to create purchase order:', err)
      } finally {
        submitting.value = false
      }
    }

    const close = () => emit('close')

    const formatDate = (value) => {
      // new Date('YYYY-MM-DD') parses as UTC midnight, which renders as the previous
      // day west of UTC; build date-only values in local time instead.
      const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value || '')
      const date = dateOnly
        ? new Date(Number(dateOnly[1]), Number(dateOnly[2]) - 1, Number(dateOnly[3]))
        : new Date(value)
      if (!value || isNaN(date.getTime())) return 'N/A'
      return date.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric', month: 'short', day: 'numeric'
      })
    }

    return {
      t,
      currentCurrency,
      translateProductName,
      formatCurrencyWithDecimals,
      form,
      purchaseOrder,
      loading,
      submitting,
      error,
      today,
      title,
      shortage,
      formTotal,
      submit,
      close,
      formatDate
    }
  }
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 600px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.25rem 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
  margin: 0;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 1.5rem;
}

.item-summary {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 1rem;
  padding: 1rem 1.25rem;
  background: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  margin-bottom: 1.5rem;
}

.item-name {
  font-weight: 600;
  color: #0f172a;
}

.item-meta {
  font-size: 0.813rem;
  color: #64748b;
  font-family: 'Monaco', 'Courier New', monospace;
  margin-top: 0.25rem;
}

.shortage {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  flex-shrink: 0;
}

.shortage-label,
.info-label {
  font-size: 0.75rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.shortage-value {
  font-size: 1.125rem;
  font-weight: 700;
  color: #dc2626;
}

.info-grid,
.po-form {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 1.25rem;
}

.info-item,
.field {
  display: flex;
  flex-direction: column;
  gap: 0.375rem;
}

.full {
  grid-column: 1 / -1;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.info-value.strong,
.total-value {
  font-weight: 700;
}

.total-value {
  font-size: 1.125rem;
  color: #0f172a;
  padding: 0.5rem 0;
}

.badge {
  display: inline-block;
  padding: 0.25rem 0.625rem;
  border-radius: 6px;
  font-size: 0.75rem;
  font-weight: 600;
  background: #dbeafe;
  color: #1e40af;
}

.field input,
.field textarea {
  padding: 0.5rem 0.75rem;
  border: 1px solid #cbd5e1;
  border-radius: 8px;
  font: inherit;
  font-size: 0.875rem;
  color: #0f172a;
  background: white;
  resize: vertical;
}

.field input:focus,
.field textarea:focus {
  outline: none;
  border-color: #2563eb;
  box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.15);
}

.state {
  padding: 1rem;
  text-align: center;
  color: #64748b;
}

.state.error {
  color: #b91c1c;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
}

.modal-footer {
  padding: 1rem 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover {
  background: #e2e8f0;
}

.btn-primary {
  background: #2563eb;
  border: 1px solid #2563eb;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1d4ed8;
}

.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@media (max-width: 560px) {
  .info-grid,
  .po-form {
    grid-template-columns: 1fr;
  }
}

.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>

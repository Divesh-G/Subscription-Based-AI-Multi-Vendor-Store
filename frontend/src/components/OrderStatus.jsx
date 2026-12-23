import StatusChip from './StatusChip.jsx';

export const ORDER_STATUS = {
  placed: ['Placed', 'n'],
  packed: ['Packed', 'g'],
  shipped: ['Shipped', 'a'],
  delivered: ['Delivered', 'f'],
  cancelled: ['Cancelled', 'r'],
};
const STEPS = [['placed', 'Placed', 'placed_at'], ['packed', 'Packed', 'packed_at'], ['shipped', 'Shipped', 'shipped_at'], ['delivered', 'Delivered', 'delivered_at']];

export function OrderChip({ status }) {
  const [label, tone] = ORDER_STATUS[status] || [status, 'n'];
  return <StatusChip tone={tone}>{label}</StatusChip>;
}

function when(iso) {
  return new Date(iso).toLocaleString('en-GB', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
}

/** Placed → Packed → Shipped → Delivered, filled squares for steps done (prototype C7). */
export function Timeline({ order }) {
  if (order.status === 'cancelled') {
    return <p className="text-[14px] font-semibold text-bad">Cancelled {{ vendor: 'by the shop', system: 'because payment did not arrive' }[order.cancelled_by] || 'by you'} · {when(order.cancelled_at)}</p>;
  }
  const reached = STEPS.findIndex(([s]) => s === order.status);
  return (
    <ol className="grid grid-cols-4">
      {STEPS.map(([key, label, stamp], i) => {
        const done = i <= reached;
        return (
          <li key={key} className="relative pr-2">
            {i < 3 && <span aria-hidden="true" className={`absolute left-4 right-0 top-[7px] h-px ${i < reached ? 'bg-forest' : 'bg-line'}`} />}
            <span aria-hidden="true" className={`relative block h-4 w-4 border-[1.5px] border-forest ${done ? 'bg-forest' : 'bg-white'}`} />
            <span className="mt-2 block text-[13.5px] font-bold">{label}{done && <span className="sr-only"> (done)</span>}</span>
            <span className="block text-[12px] text-mute">
              {order[stamp] ? when(order[stamp]) : key === 'delivered' ? `By ${new Date(order.promised_by).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })}` : ''}
            </span>
          </li>
        );
      })}
    </ol>
  );
}

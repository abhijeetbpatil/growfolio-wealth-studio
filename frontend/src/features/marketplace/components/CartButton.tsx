import { Link } from '@tanstack/react-router'
import { Check, ShoppingCart } from 'lucide-react'

import { Button } from '@/components/ui/button'

import { useCartToggle } from '../hooks/useMarketplace'

type Props = {
  pick: { id: string; title: string; in_cart: boolean; purchased: boolean }
  size?: 'sm' | 'default'
}

/** Add to cart, take back out, or, once bought, open the research. */
export function CartButton({ pick, size = 'sm' }: Props) {
  const toggle = useCartToggle()
  if (pick.purchased)
    return (
      <Button asChild size={size} variant="secondary">
        <Link to="/marketplace/$id" params={{ id: pick.id }}>
          Open research
        </Link>
      </Button>
    )
  const busy = toggle.isPending && toggle.variables.id === pick.id
  return (
    <Button
      size={size}
      variant={pick.in_cart ? 'outline' : 'default'}
      aria-pressed={pick.in_cart}
      aria-label={pick.in_cart ? `Remove ${pick.title} from cart` : `Add ${pick.title} to cart`}
      disabled={busy}
      onClick={() => toggle.mutate({ id: pick.id, add: !pick.in_cart, title: pick.title })}
    >
      {pick.in_cart ? <Check aria-hidden /> : <ShoppingCart aria-hidden />}
      {pick.in_cart ? 'In cart' : 'Add to cart'}
    </Button>
  )
}

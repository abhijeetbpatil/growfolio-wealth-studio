import { Link } from '@tanstack/react-router'
import { Search } from 'lucide-react'
import { useState } from 'react'

import { Input } from '@/components/ui/input'

import { CATEGORY_LABEL } from '../categories'
import { CalculatorFinder } from '../components/CalculatorFinder'
import { useCatalogue } from '../hooks/useCalculators'
import type { Category } from '../types'

export function CalculatorsPage() {
  const catalogue = useCatalogue()
  const [q, setQ] = useState('')
  const needle = q.trim().toLowerCase()
  const matches = needle
    ? catalogue.filter((c) => `${c.name} ${c.summary}`.toLowerCase().includes(needle))
    : catalogue

  return (
    <div className="grid gap-10">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div className="max-w-prose">
          <h1 className="text-3xl font-semibold sm:text-4xl">Calculators</h1>
          <p className="mt-2 text-muted-foreground">
            Work out what a plan is worth before you commit to it. Results update as you type, and
            you can save any of them.
          </p>
        </div>
        <div className="relative w-full sm:w-72">
          <Search className="absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
          <Input
            type="search"
            aria-label="Find a calculator"
            placeholder="Find a calculator"
            className="pl-9"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
      </header>

      <CalculatorFinder />

      {matches.length === 0 ? (
        <p className="text-muted-foreground">
          No calculator matches “{q.trim()}”. Try a broader word, like “loan” or “retire”.
        </p>
      ) : (
        (Object.keys(CATEGORY_LABEL) as Category[]).map((cat) => {
          const items = matches.filter((c) => c.category === cat)
          if (items.length === 0) return null
          return (
            <section key={cat} aria-labelledby={`cat-${cat}`} className="grid gap-3">
              <h2 id={`cat-${cat}`} className="text-lg font-semibold">
                {CATEGORY_LABEL[cat]}
              </h2>
              <ul className="grid gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-2">
                {items.map((c) => (
                  <li key={c.key} className="bg-card sm:last:odd:col-span-2">
                    <Link
                      to="/calculators/$key"
                      params={{ key: c.key }}
                      className="block h-full px-5 py-4 hover:bg-accent focus-visible:bg-accent focus-visible:outline-none"
                    >
                      <span className="font-semibold">{c.name}</span>
                      <span className="mt-0.5 block text-sm text-muted-foreground">
                        {c.summary}
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )
        })
      )}
    </div>
  )
}

import { useQuery } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import { useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { TenantPicker } from '@/features/admin-tenants/components/TenantPicker'
import { EntitySheet } from '@/features/wealth/components/EntitySheet'
import { RowActions } from '@/features/wealth/components/RowActions'
import type { FaqSuggestion } from '@/features/ai/types'

import { FaqForm } from '../components/FaqForm'
import { UnansweredQuestions } from '../components/UnansweredQuestions'
import { adminFaqsQuery, useDeleteFaq } from '../hooks/useContent'
import type { Faq } from '../types'

/** What the sheet edits: an existing question, a new one, or a new one from an AI suggestion. */
type Editing = { faq?: Faq; suggestion?: FaqSuggestion }

export function AdminFaqsPage() {
  const [tenant, setTenant] = useState<string>()
  const { data, isError } = useQuery(adminFaqsQuery(tenant))
  const [editing, setEditing] = useState<Editing | null>(null)
  const close = () => setEditing(null)
  const categories = [...new Set((data ?? []).flatMap((f) => (f.category ? [f.category] : [])))]

  return (
    <div className="grid gap-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-3xl font-semibold">Help questions</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            What signed-in people see on the Help page, grouped by section in this order.
          </p>
        </div>
        <div className="flex flex-wrap items-end gap-3">
          <TenantPicker value={tenant} emptyLabel="Your tenant" onChange={setTenant} />
          <Button onClick={() => setEditing({})}>
            <Plus aria-hidden />
            Add a question
          </Button>
        </div>
      </header>

      <div className="overflow-x-auto rounded-lg border bg-card">
        <table className="w-full text-sm">
          <thead className="border-b text-left text-muted-foreground">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">
                Question
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Section
              </th>
              <th scope="col" className="px-4 py-3 text-right font-medium">
                Order
              </th>
              <th scope="col" className="px-4 py-3 font-medium">
                Shown
              </th>
              <th scope="col" className="px-4 py-3">
                <span className="sr-only">Actions</span>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y">
            {isError ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-destructive">
                  Couldn’t load questions. Refresh the page to try again.
                </td>
              </tr>
            ) : !data ? null : data.length === 0 ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center text-muted-foreground">
                  No questions yet. Add the ones people ask you most.
                </td>
              </tr>
            ) : (
              data.map((f) => <FaqRow key={f.id} faq={f} onEdit={() => setEditing({ faq: f })} />)
            )}
          </tbody>
        </table>
      </div>

      <UnansweredQuestions tenant={tenant} onUse={(suggestion) => setEditing({ suggestion })} />

      <EntitySheet
        open={editing !== null}
        onClose={close}
        title={editing?.faq ? 'Edit question' : 'Add a question'}
      >
        {editing ? (
          <FaqForm
            key={editing.faq?.id ?? editing.suggestion?.question_ids.join() ?? 'new'}
            faq={editing.faq}
            suggestion={editing.suggestion}
            tenant={tenant}
            categories={categories}
            onDone={close}
          />
        ) : null}
      </EntitySheet>
    </div>
  )
}

function FaqRow({ faq: f, onEdit }: { faq: Faq; onEdit: () => void }) {
  const del = useDeleteFaq()
  return (
    <tr>
      <td className="max-w-md px-4 py-3">
        <p className="font-medium">{f.question}</p>
        <p className="line-clamp-2 text-muted-foreground">{f.answer}</p>
      </td>
      <td className="px-4 py-3">
        {f.category ?? <span className="text-muted-foreground">None</span>}
      </td>
      <td className="num px-4 py-3 text-right">{f.position}</td>
      <td className="px-4 py-3">
        {f.is_active ? (
          <Badge variant="secondary">Shown</Badge>
        ) : (
          <Badge variant="outline" className="text-muted-foreground">
            Hidden
          </Badge>
        )}
      </td>
      <td className="px-4 py-3">
        <RowActions
          name={f.question}
          onEdit={onEdit}
          deleting={del.isPending}
          onDelete={() => del.mutate({ id: f.id, name: f.question })}
        />
      </td>
    </tr>
  )
}

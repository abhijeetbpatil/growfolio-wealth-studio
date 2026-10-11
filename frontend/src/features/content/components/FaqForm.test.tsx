import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { renderWithRouter } from '@/test/render'

import { createFaq, updateFaq } from '../services/content.api'
import type { Faq } from '../types'
import { FaqForm } from './FaqForm'

vi.mock('../services/content.api', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  createFaq: vi.fn(),
  updateFaq: vi.fn(),
}))

const faq: Faq = {
  id: 'f1',
  question: 'Is my data private?',
  answer: 'Yes.',
  category: 'Privacy',
  position: 2,
  is_active: true,
}

describe('FaqForm', () => {
  beforeEach(() => vi.clearAllMocks())

  it('adds a question with a numeric order and no section', async () => {
    vi.mocked(createFaq).mockResolvedValue(faq)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<FaqForm tenant="t1" categories={[]} onDone={onDone} />)
    await user.type(screen.getByLabelText('Question'), 'How do I add money?')
    await user.type(screen.getByLabelText('Answer'), 'Ask your admin.')
    await user.clear(screen.getByLabelText('Order'))
    await user.type(screen.getByLabelText('Order'), '5')
    await user.click(screen.getByRole('button', { name: 'Add question' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(vi.mocked(createFaq).mock.calls[0]![0]).toEqual({
      id: null,
      tenant: 't1',
      body: {
        question: 'How do I add money?',
        answer: 'Ask your admin.',
        category: null,
        position: 5,
        is_active: true,
      },
    })
  })

  it('starts an AI suggestion hidden and resolves the questions it answers', async () => {
    vi.mocked(createFaq).mockResolvedValue(faq)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(
      <FaqForm
        suggestion={{
          question: 'Can I download my tax report?',
          answer: 'Yes, from Tax planner.',
          category: 'Tax',
          examples: ['Tax report pdf?'],
          question_ids: ['q1', 'q2'],
          claims_to_verify: [],
          findings: [],
        }}
        categories={[]}
        onDone={onDone}
      />,
    )
    expect(screen.getByLabelText('Shown on the Help page')).not.toBeChecked()
    await user.click(screen.getByRole('button', { name: 'Add question' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(vi.mocked(createFaq).mock.calls[0]![0]).toMatchObject({
      id: null,
      body: {
        question: 'Can I download my tax report?',
        category: 'Tax',
        is_active: false,
        resolves: ['q1', 'q2'],
      },
    })
  })

  it('clears the section on edit and checks the order', async () => {
    vi.mocked(updateFaq).mockResolvedValue(faq)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<FaqForm faq={faq} categories={['Privacy']} onDone={onDone} />)
    await user.clear(screen.getByLabelText('Order'))
    await user.type(screen.getByLabelText('Order'), '-1')
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    expect(await screen.findByText('Enter a whole number from 0 to 9999')).toBeInTheDocument()
    expect(updateFaq).not.toHaveBeenCalled()

    await user.clear(screen.getByLabelText('Order'))
    await user.type(screen.getByLabelText('Order'), '1')
    await user.clear(screen.getByLabelText('Section (optional)'))
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(vi.mocked(updateFaq).mock.calls[0]![0]).toMatchObject({
      id: 'f1',
      body: { category: null, position: 1 },
    })
  })
})

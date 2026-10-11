import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import * as access from '@/features/ai/services/access.api'
import { draftPost } from '@/features/ai/services/assist.api'
import { renderWithRouter } from '@/test/render'

import { createPost, updatePost } from '../services/content.api'
import type { PostAdmin } from '../types'
import { PostForm } from './PostForm'

vi.mock('@/features/ai/services/access.api')
vi.mock('@/features/ai/services/assist.api')
vi.mock('../services/content.api', async (importOriginal) => ({
  ...(await importOriginal<object>()),
  createPost: vi.fn(),
  updatePost: vi.fn(),
}))

const post: PostAdmin = {
  id: 'p1',
  slug: 'sip-basics',
  title: 'SIP basics',
  summary: 'What a SIP is and why it helps.',
  body: '## Hello',
  cover_image_url: 'https://example.com/cover.jpg',
  tags: ['sip'],
  author_name: 'Asha Rao',
  is_featured: false,
  is_published: true,
  published_at: '2026-10-01T10:00:00Z',
  updated_at: '2026-10-01T10:00:00Z',
}

describe('PostForm', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    vi.mocked(access.fetchAccess).mockResolvedValue({
      balance_inr: '0',
      disclaimer: '',
      features: [],
    })
    vi.mocked(access.postEvent).mockResolvedValue(undefined)
  })

  it('creates a draft, leaving the web address to the API and tidying topics', async () => {
    vi.mocked(createPost).mockResolvedValue(post)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<PostForm tenant="t1" author="Asha Rao" onDone={onDone} />)
    await user.type(screen.getByLabelText('Title'), 'SIP vs lumpsum')
    await user.type(screen.getByLabelText('Summary'), 'When a monthly SIP wins.')
    await user.type(screen.getByLabelText('Post'), 'It depends.')
    await user.type(screen.getByLabelText('Topics (optional)'), 'SIP, basics, sip, ')
    await user.click(screen.getByRole('button', { name: 'Add post' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(vi.mocked(createPost).mock.calls[0]![0]).toEqual({
      id: null,
      tenant: 't1',
      body: {
        title: 'SIP vs lumpsum',
        slug: null,
        summary: 'When a monthly SIP wins.',
        body: 'It depends.',
        cover_image_url: null,
        tags: ['sip', 'basics'],
        author_name: 'Asha Rao',
        is_featured: false,
        is_published: false,
      },
    })
  })

  it('rejects a plain-http cover and a bad web address without calling the API', async () => {
    const user = userEvent.setup()
    await renderWithRouter(<PostForm author="Asha Rao" onDone={() => {}} />)
    await user.type(screen.getByLabelText('Web address'), 'Not A Slug')
    await user.type(screen.getByLabelText('Cover image address (optional)'), 'http://x.com/a.jpg')
    await user.click(screen.getByRole('button', { name: 'Add post' }))
    expect(
      await screen.findByText('Lowercase letters, numbers and single hyphens'),
    ).toBeInTheDocument()
    expect(screen.getByText('Use an https:// image address')).toBeInTheDocument()
    expect(createPost).not.toHaveBeenCalled()
  })

  it('clears a removed cover on edit and previews the Markdown', async () => {
    vi.mocked(updatePost).mockResolvedValue(post)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<PostForm post={post} author="Someone else" onDone={onDone} />)
    expect(screen.getByLabelText('Author')).toHaveValue('Asha Rao')
    await user.click(screen.getByRole('button', { name: 'Preview' }))
    // The preview lazy-loads react-markdown; the first import is slow in jsdom.
    expect(
      await screen.findByRole('heading', { name: 'Hello' }, { timeout: 10_000 }),
    ).toBeInTheDocument()
    await user.clear(screen.getByLabelText('Cover image address (optional)'))
    await user.click(screen.getByRole('button', { name: 'Save changes' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    const { id, body } = vi.mocked(updatePost).mock.calls[0]![0]
    expect(id).toBe('p1')
    expect(body).toMatchObject({ slug: 'sip-basics', cover_image_url: null, is_published: true })
  })

  it('fills the form from an AI draft, shows what to check, and records that it was kept', async () => {
    vi.mocked(access.fetchAccess).mockResolvedValue({
      balance_inr: '0',
      disclaimer: '',
      features: [
        {
          key: 'admin.blog.draft',
          label: 'Blog post draft',
          audience: 'admin',
          allowed: true,
          reason: null,
          message: null,
          price_inr: '0',
        },
      ],
    })
    vi.mocked(draftPost).mockResolvedValue({
      usage_id: 'u1',
      charged_inr: '0',
      draft: {
        title: 'Old vs new regime',
        summary: 'Which one suits a salaried earner.',
        body: '## Start here',
        tags: ['tax', 'regime'],
        claims_to_verify: ['The 80C limit is 1.5 lakh'],
      },
      findings: [{ code: 'missing_disclaimer', message: 'Add the disclaimer.', excerpt: null }],
    })
    vi.mocked(createPost).mockResolvedValue(post)
    const onDone = vi.fn()
    const user = userEvent.setup()
    await renderWithRouter(<PostForm author="Asha Rao" onDone={onDone} />)

    await user.click(await screen.findByRole('button', { name: 'Draft with AI' }))
    await user.type(screen.getByLabelText('What’s the post about?'), 'Old vs new tax regime')
    await user.click(screen.getByRole('button', { name: 'Write a draft' }))

    expect(await screen.findByText('2 things to check')).toBeInTheDocument()
    expect(screen.getByText('Add the disclaimer.')).toBeInTheDocument()
    expect(screen.getByText('“The 80C limit is 1.5 lakh”')).toBeInTheDocument()
    expect(screen.getByLabelText('Title')).toHaveValue('Old vs new regime')
    expect(screen.getByLabelText('Topics (optional)')).toHaveValue('tax, regime')
    expect(draftPost).toHaveBeenCalledWith({ topic: 'Old vs new tax regime', notes: '' })

    await user.click(screen.getByRole('button', { name: 'Add post' }))
    await waitFor(() => expect(onDone).toHaveBeenCalled())
    expect(access.postEvent).toHaveBeenCalledWith('admin.blog.draft', 'accepted', 'u1')
  })

  it('offers no AI draft to someone without the AI permission', async () => {
    await renderWithRouter(<PostForm author="Asha Rao" onDone={() => {}} />)
    await waitFor(() => expect(access.fetchAccess).toHaveBeenCalled())
    expect(screen.queryByRole('button', { name: 'Draft with AI' })).not.toBeInTheDocument()
  })
})

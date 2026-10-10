import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { renderWithRouter } from '@/test/render'

import { createPost, updatePost } from '../services/content.api'
import type { PostAdmin } from '../types'
import { PostForm } from './PostForm'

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
  beforeEach(() => vi.clearAllMocks())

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
})

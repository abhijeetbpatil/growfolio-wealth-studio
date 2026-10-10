import { useSuspenseQuery } from '@tanstack/react-query'
import { getRouteApi, Link } from '@tanstack/react-router'
import { ArrowLeft } from 'lucide-react'
import { lazy, Suspense } from 'react'

import { PostMeta, TagLinks } from '../components/PostMeta'
import { postQuery } from '../hooks/useContent'

const Markdown = lazy(() => import('../components/Markdown'))
const route = getRouteApi('/_app/blog/$slug')

export function PostPage() {
  const { slug } = route.useParams()
  const post = useSuspenseQuery(postQuery(slug)).data

  return (
    <article className="mx-auto grid w-full max-w-2xl gap-6">
      <Link
        to="/blog"
        className="inline-flex w-fit items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-4" aria-hidden />
        All posts
      </Link>
      <header className="grid gap-4">
        <h1 className="text-4xl font-semibold sm:text-5xl">{post.title}</h1>
        <p className="text-xl text-muted-foreground">{post.summary}</p>
        <PostMeta
          publishedAt={post.published_at}
          minutes={post.reading_minutes}
          author={post.author_name}
        />
      </header>
      {post.cover_image_url ? (
        <img
          src={post.cover_image_url}
          alt=""
          className="aspect-[16/9] w-full rounded-lg border object-cover"
        />
      ) : null}
      <div className="text-lg">
        <Suspense fallback={<p className="text-muted-foreground">Loading the post…</p>}>
          <Markdown>{post.body}</Markdown>
        </Suspense>
      </div>
      <footer className="grid gap-3 border-t pt-6">
        <TagLinks tags={post.tags} />
        <p className="text-sm text-muted-foreground">
          Posts are general information, not advice for your situation.
        </p>
      </footer>
    </article>
  )
}

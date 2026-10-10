import ReactMarkdown, { type Components } from 'react-markdown'

const external = (href?: string) => !!href && /^https?:\/\//.test(href)

// Hoisted so ReactMarkdown sees the same object every render.
const components: Components = {
  h1: (p) => <h2 className="mt-10 mb-3 text-2xl font-semibold" {...p} />,
  h2: (p) => <h2 className="mt-10 mb-3 text-2xl font-semibold" {...p} />,
  h3: (p) => <h3 className="mt-8 mb-2 text-xl font-semibold" {...p} />,
  h4: (p) => <h4 className="mt-6 mb-2 font-semibold" {...p} />,
  p: (p) => <p className="my-4" {...p} />,
  ul: (p) => <ul className="my-4 list-disc space-y-1 pl-6" {...p} />,
  ol: (p) => <ol className="my-4 list-decimal space-y-1 pl-6" {...p} />,
  blockquote: (p) => (
    <blockquote className="my-6 border-l-4 border-primary/40 pl-4 text-muted-foreground" {...p} />
  ),
  hr: () => <hr className="my-10 border-border" />,
  code: (p) => <code className="rounded bg-muted px-1 py-0.5 font-mono text-[0.9em]" {...p} />,
  pre: (p) => <pre className="my-6 overflow-x-auto rounded-lg bg-muted p-4 text-sm" {...p} />,
  table: (p) => (
    <div className="my-6 overflow-x-auto">
      <table className="num w-full text-sm" {...p} />
    </div>
  ),
  th: (p) => <th className="border-b px-3 py-2 text-left font-medium" {...p} />,
  td: (p) => <td className="border-b px-3 py-2" {...p} />,
  img: ({ alt, ...p }) => (
    <img alt={alt ?? ''} loading="lazy" className="my-6 max-w-full rounded-lg" {...p} />
  ),
  a: ({ href, ...p }) => (
    <a
      href={href}
      className="font-medium text-primary underline underline-offset-4"
      {...(external(href) ? { target: '_blank', rel: 'noopener noreferrer' } : {})}
      {...p}
    />
  ),
}

/**
 * Admin-written Markdown. Raw HTML is dropped and unsafe link protocols are stripped
 * (react-markdown's default URL filter), so a post can't run script in a reader's browser.
 * Default export so pages can lazy-load it; it's the only user of react-markdown.
 */
export default function Markdown({ children }: { children: string }) {
  return (
    <div className="leading-relaxed">
      <ReactMarkdown skipHtml components={components}>
        {children}
      </ReactMarkdown>
    </div>
  )
}

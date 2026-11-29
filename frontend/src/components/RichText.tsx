/**
 * Displays stored rich text. The backend already cleaned it (nh3 allow-list); DOMPurify
 * runs again here with the same allow-list as defence in depth, so even a bug or an old
 * row in the database cannot run scripts in this browser.
 */

import DOMPurify from 'dompurify'
import { useMemo } from 'react'

const ALLOWED_TAGS = [
  'p',
  'br',
  'h1',
  'h2',
  'h3',
  'strong',
  'b',
  'em',
  'i',
  'u',
  's',
  'ul',
  'ol',
  'li',
  'blockquote',
  'code',
  'pre',
  'a',
]

export default function RichText({ html }: { html: string }) {
  const clean = useMemo(
    () =>
      DOMPurify.sanitize(html, {
        ALLOWED_TAGS,
        ALLOWED_ATTR: ['href', 'title', 'rel'],
        ALLOWED_URI_REGEXP: /^(?:https?:|mailto:)/i,
      }),
    [html],
  )
  return <div className="rich-text" dangerouslySetInnerHTML={{ __html: clean }} />
}

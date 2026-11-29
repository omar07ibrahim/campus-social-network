/**
 * Rich-text editor (TipTap) with a small toolbar: headings, bold, italic, lists, quote, links.
 *
 * Produces HTML. The backend cleans it with an allow-list before storing (ADR-06), so this
 * component only offers formatting that survives that cleaning.
 */

import { EditorContent, useEditor } from '@tiptap/react'
import StarterKit from '@tiptap/starter-kit'
import { useEffect } from 'react'

const SAFE_LINK = /^(https?:\/\/|mailto:)/i

interface Props {
  value: string
  onChange: (html: string) => void
  /** Change this to replace the editor content with `value` (e.g. after a merge). */
  resetKey?: number
  placeholder?: string
  ariaLabel?: string
}

export default function RichTextEditor({
  value,
  onChange,
  resetKey,
  ariaLabel = 'Post text',
}: Props) {
  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: { levels: [2, 3] },
        link: { openOnClick: false, autolink: true, protocols: ['http', 'https', 'mailto'] },
      }),
    ],
    content: value,
    editorProps: { attributes: { class: 'editor-area', 'aria-label': ariaLabel, role: 'textbox' } },
    onUpdate: ({ editor: e }) => onChange(e.isEmpty ? '' : e.getHTML()),
  })

  useEffect(() => {
    if (editor && resetKey !== undefined) editor.commands.setContent(value, { emitUpdate: false })
    // Only an explicit reset should overwrite what the user is typing.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [editor, resetKey])

  if (!editor) return null

  const setLink = () => {
    const previous = editor.getAttributes('link').href as string | undefined
    const url = window.prompt(
      'Link (https://… or mailto:…). Leave empty to remove.',
      previous ?? 'https://',
    )
    if (url === null) return
    if (url.trim() === '') {
      editor.chain().focus().unsetLink().run()
      return
    }
    if (!SAFE_LINK.test(url.trim())) {
      window.alert('Only http, https and mailto links are allowed.')
      return
    }
    editor.chain().focus().extendMarkRange('link').setLink({ href: url.trim() }).run()
  }

  const button = (label: string, title: string, active: boolean, run: () => void) => (
    <button
      type="button"
      title={title}
      aria-label={title}
      aria-pressed={active}
      className={active ? 'active' : ''}
      onClick={run}
    >
      {label}
    </button>
  )

  return (
    <div className="editor">
      <div className="toolbar" role="toolbar" aria-label="Formatting">
        {button('H2', 'Heading', editor.isActive('heading', { level: 2 }), () =>
          editor.chain().focus().toggleHeading({ level: 2 }).run(),
        )}
        {button('H3', 'Subheading', editor.isActive('heading', { level: 3 }), () =>
          editor.chain().focus().toggleHeading({ level: 3 }).run(),
        )}
        {button('B', 'Bold', editor.isActive('bold'), () =>
          editor.chain().focus().toggleBold().run(),
        )}
        {button('I', 'Italic', editor.isActive('italic'), () =>
          editor.chain().focus().toggleItalic().run(),
        )}
        {button('• List', 'Bullet list', editor.isActive('bulletList'), () =>
          editor.chain().focus().toggleBulletList().run(),
        )}
        {button('1. List', 'Numbered list', editor.isActive('orderedList'), () =>
          editor.chain().focus().toggleOrderedList().run(),
        )}
        {button('❝', 'Quote', editor.isActive('blockquote'), () =>
          editor.chain().focus().toggleBlockquote().run(),
        )}
        {button('Link', 'Link', editor.isActive('link'), setLink)}
      </div>
      <EditorContent editor={editor} />
    </div>
  )
}

/** Small status/error line. */

export default function Notice({
  text,
  kind = 'error',
}: {
  text: string | null
  kind?: 'error' | 'info'
}) {
  if (!text) return null
  return (
    <p className={`notice ${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      {text}
    </p>
  )
}

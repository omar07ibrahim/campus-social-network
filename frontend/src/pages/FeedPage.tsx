/** Campus feed: posts I may see, newest first, with live updates on the feed channel. */

import { useCallback, useEffect, useState } from 'react'

import { api, errorText } from '../api/client'
import type { Post } from '../api/types'
import Composer from '../components/Composer'
import Notice from '../components/Notice'
import PostCard from '../components/PostCard'
import { useChannel, useRefetchOnReconnect } from '../realtime/hooks'

export default function FeedPage() {
  const [posts, setPosts] = useState<Post[]>([])
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(() => {
    api<Post[]>('/posts?limit=50')
      .then((p) => {
        setPosts(p)
        setError(null)
      })
      .catch((err) => setError(errorText(err)))
  }, [])

  useEffect(load, [load])
  useRefetchOnReconnect(load)

  const addPost = (post: Post) =>
    setPosts((list) => (list.some((p) => p.id === post.id) ? list : [post, ...list]))
  const removePost = (id: number) => setPosts((list) => list.filter((p) => p.id !== id))

  // The server only sends events this user may see; the page just applies them.
  useChannel('feed', (msg) => {
    if (msg.type === 'post.created' || msg.type === 'post.restored') addPost(msg.post as Post)
    if (msg.type === 'post.hidden') removePost(msg.post_id as number)
  })

  return (
    <main>
      <Composer onPosted={addPost} />
      <Notice text={error} />
      {posts.length === 0 && !error && <p className="muted">No posts yet. Be the first!</p>}
      {posts.map((p) => (
        <PostCard key={p.id} post={p} onHidden={removePost} />
      ))}
    </main>
  )
}

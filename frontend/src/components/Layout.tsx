import type { ReactNode } from 'react'
import Sidebar from './Sidebar'
import Header from './Header'

interface Props {
  children: ReactNode
}

export default function Layout({ children }: Props) {
  return (
    <div className="app-shell">
      <Sidebar />
      <div className="main-content">
        <Header />
        <main className="page-content">{children}</main>
      </div>
    </div>
  )
}

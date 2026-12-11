import { Link } from 'react-router-dom'
import { Page } from '../components/Page'
import { useT } from '../i18n'

export function NotFoundPage() {
  const t = useT()
  return (
    <Page title={t('title.notFound')}>
      <p>{t('notFound.body')}</p>
      <Link to="/">{t('notFound.home')}</Link>
    </Page>
  )
}

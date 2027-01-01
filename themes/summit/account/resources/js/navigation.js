// The theme supplies the destination, never a query parameter or the previous page.
const settings = JSON.parse(document.getElementById('environment').textContent)
const portal = new URL(settings.logoUrl, location.origin)

function installHomeLink() {
  const home = document.createElement('a')
  home.className = 'summit-home'
  home.href = portal.href
  home.textContent = settings.locale.toLowerCase().startsWith('zh') ? '返回主页' : 'Back to home'

  // The account SPA mounts asynchronously and can replace its masthead on navigation.
  const attach = () => {
    if (home.isConnected) return
    const content = document.querySelector('[data-testid="page-header"] .pf-v5-c-masthead__content')
    if (content) content.before(home)
  }
  attach()
  new MutationObserver(attach).observe(document.body, {childList: true, subtree: true})
}

if (portal.protocol === 'https:' || (portal.protocol === 'http:' && portal.hostname === '127.0.0.1')) {
  installHomeLink()
}

self.addEventListener('push', event => {
  let data = {title: 'Cater · Lembrete', body: 'Você tem uma tarefa pendente.'};
  try { data = {...data, ...event.data.json()}; } catch (_) { /* Use the default message. */ }
  event.waitUntil(self.registration.showNotification(data.title, {
    body: data.body,
    icon: '/static/sprites/cater-logo.png?v=3',
    badge: '/static/sprites/cater-logo.png?v=3',
    tag: `cater-todo-${data.todo_id || 'reminder'}`,
    renotify: true,
    data: {url: '/', todo_id: data.todo_id}
  }));
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil(clients.matchAll({type: 'window', includeUncontrolled: true}).then(windows => {
    const open = windows.find(client => new URL(client.url).pathname === '/');
    return open ? open.focus() : clients.openWindow('/');
  }));
});

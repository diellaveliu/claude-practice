import { Component, inject, signal } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { ThemeService } from './theme.service';

interface Todo {
  id: number;
  title: string;
  done: boolean;
}

@Component({
  selector: 'app-root',
  imports: [FormsModule],
  styleUrl: './app.css',
  templateUrl: './app.html',
})
export class App {
  private http = inject(HttpClient);
  protected themeService = inject(ThemeService);

  protected todos = signal<Todo[]>([]);
  protected newTitle = '';

  constructor() {
    this.load();
  }

  private load() {
    this.http.get<Todo[]>('/api/todos').subscribe((t) => this.todos.set(t));
  }

  protected add() {
    const title = this.newTitle.trim();
    if (!title) return;
    this.http.post<Todo>('/api/todos', { title }).subscribe((t) => {
      this.todos.update((list) => [...list, t]);
      this.newTitle = '';
    });
  }

  protected toggleDone(todo: Todo) {
    this.http
      .patch<Todo>(`/api/todos/${todo.id}`, { done: !todo.done })
      .subscribe((u) => this.todos.update((list) => list.map((t) => (t.id === u.id ? u : t))));
  }

  protected remove(todo: Todo) {
    this.http
      .delete(`/api/todos/${todo.id}`)
      .subscribe(() => this.todos.update((list) => list.filter((t) => t.id !== todo.id)));
  }
}

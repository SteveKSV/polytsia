import React from 'react';
import { LogOut, User, BookOpen, Clock3 } from 'lucide-react';
import { PageCard } from '../components/PageCard';
import { BackLink } from '../components/BackLink';

export function ProfileScreen({ user, sessions, onBack, onHistory, onLogout }) {
  const totalMinutes = sessions.reduce((sum, session) => sum + Number(session.minutes || 0), 0);
  const recentSession = sessions[sessions.length - 1];

  return (
    <div>
      <BackLink onClick={onBack} label="Повернутися до читання" />

      <PageCard style={{ marginTop: 12 }} className="profile-card">
        <div className="profile-header">
          <div className="profile-avatar">{(user?.name || 'П').charAt(0).toUpperCase()}</div>
          <div>
            <div className="profile-name">{user?.name || 'Гість'}</div>
            <div className="profile-email">{user?.email || 'guest@polychka.app'}</div>
          </div>
        </div>

        <div className="profile-stat-grid">
          <div className="profile-stat">
            <div className="profile-stat-label">Сесій</div>
            <div className="profile-stat-value">{sessions.length}</div>
          </div>
          <div className="profile-stat">
            <div className="profile-stat-label">Хвилин</div>
            <div className="profile-stat-value">{totalMinutes}</div>
          </div>
          <div className="profile-stat">
            <div className="profile-stat-label">Остання</div>
            <div className="profile-stat-value">{recentSession ? recentSession.minutes : 0} хв</div>
          </div>
        </div>

        <div className="profile-info-box">
          <div className="profile-info-row">
            <div className="profile-info-icon"><User size={16} /></div>
            <span>Профіль активний</span>
          </div>
          <div className="profile-info-row">
            <div className="profile-info-icon"><BookOpen size={16} /></div>
            <span>{sessions.length ? 'Маєш збережену історію читань' : 'Ще немає збережених сесій'}</span>
          </div>
          <div className="profile-info-row">
            <div className="profile-info-icon"><Clock3 size={16} /></div>
            <span>{sessions.length ? `Остання сесія: ${recentSession?.textTitle || '—'}` : 'Почни своє перше читання'}</span>
          </div>
        </div>

        {sessions.length > 0 ? (
          <div className="previous-reading-card">
            <div className="previous-reading-label">Попереднє читання</div>
            <div className="previous-reading-title">{recentSession.textTitle}</div>
            <div className="previous-reading-meta">
              {new Date(recentSession.date).toLocaleDateString('uk-UA')} · {recentSession.minutes} хв
            </div>
            <div className="previous-reading-mood">
              До: {recentSession.before.anxiety}/{recentSession.before.sadness}/{recentSession.before.fatigue}/{recentSession.before.energy}
              {' '} → {' '}
              Після: {recentSession.after.anxiety}/{recentSession.after.sadness}/{recentSession.after.fatigue}/{recentSession.after.energy}
            </div>
          </div>
        ) : (
          <div className="previous-reading-empty">
            <div className="previous-reading-label">Тут буде твоє попереднє читання</div>
            <p>
              У тебе ще немає збережених сесій. Пройди одну коротку оцінку емоційного стану і почни своє перше читання.
            </p>
          </div>
        )}

        <div className="profile-actions">
          <button onClick={onHistory} className="primary-button profile-action-button">Переглянути історію</button>
          <button onClick={onLogout} className="logout-button">
            <LogOut size={15} /> Вийти
          </button>
        </div>
      </PageCard>
    </div>
  );
}

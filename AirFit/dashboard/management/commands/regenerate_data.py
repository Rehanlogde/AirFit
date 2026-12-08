from datetime import date
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from dashboard.data_generation import generate

class Command(BaseCommand):
    help = 'Regenerate deterministic synthetic daily data (default: through yesterday in India).'

    def add_arguments(self, parser):
        parser.add_argument('--seed', type=int, default=42)
        parser.add_argument('--location', default='Pune')
        parser.add_argument('--end-date', type=date.fromisoformat)
        parser.add_argument('--days', type=int, default=1096)

    def handle(self, *args, **options):
        try:
            count = generate(settings.DATA_DIR, options['seed'], options['location'], options['end_date'], options['days'])
        except (ValueError, OSError) as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f'Generated {count} synthetic origins and 12 advisory rows.'))

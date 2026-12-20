"""Démarrage de Ray, au même endroit pour les campagnes, l'apprentissage fédéré et le dimensionnement.

[Cours systèmes distribués — Ray] Ray lance plusieurs processus avant d'accepter la première tâche.
Il abandonne au bout de 30 s, une limite écrite en dur dans la bibliothèque. Sur un ordinateur portable
occupé, cette limite est parfois atteinte : on essaie alors une seconde fois.
"""

from __future__ import annotations

ATTEMPTS = 2


def start_ray(workers: int) -> None:
    """Démarre Ray sur cette machine s'il ne tourne pas déjà ; l'erreur du dernier essai est transmise."""
    import ray

    for attempt in range(1, ATTEMPTS + 1):
        if ray.is_initialized():
            return
        try:
            # « local » : toujours un Ray à nous, jamais celui d'un autre programme.
            ray.init(
                address="local",
                num_cpus=workers,
                include_dashboard=False,
                log_to_driver=False,
                logging_level="ERROR",
            )
        except Exception as error:  # Ray lève une exception générique pour un démarrage trop lent
            ray.shutdown()
            if attempt == ATTEMPTS or "timed out during startup" not in str(error):
                raise

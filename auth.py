import numpy as np
import itertools
import random

import torch

from conym import ConymAPI
from models.classification import ClassificationModel
from storage import EmbeddingStorage


class AuthenticationModule:
    def __init__(self, config):
        self.config = config
        self.auth_mapping = {}
        self.conym = None
        if config.use_conym:
            self.conym = ConymAPI(base_url=config.conym["url"], cert=(config.conym["cert"], config.conym["cert_key"]))
        self.db = EmbeddingStorage(config.redis_host, config.redis_port, config.redis_password)
        self.device = torch.device('mps' if torch.backends.mps.is_available() else 'cpu')

        self.load_models()

    def is_up(self):
        conym_up = True if not self.config.use_conym else self.conym.pseudonym_list() is not None
        return self.db.is_up() and conym_up

    def get_pseudonyms(self):
        la = list(self.auth_mapping.keys())
        lb = list(self.conym.pseudonym_list()) if self.config.use_conym else []
        return set(la + lb)

    def load_models(self):
        self.models = {}
        for model in self.config.models:
            d_model = self.config.models[model]
            self.models[model] = ClassificationModel(d_model[1], d_model[2])
            self.models[model].load_state_dict(torch.load(d_model[0], weights_only=True, map_location=self.device))
            self.models[model].to(self.device)
            self.models[model].eval()

    def submit_score(self, pseudonym, score):
        self.auth_mapping[pseudonym] = score
        if self.config.use_conym:
            self.conym.register_pseudonym(pseudonym)
            self.conym.update_authentication_status(pseudonym, score, "general")

    def perform_authentication(self, pseudonym, embeddings):
        # 1. check mandatory data sources
        opt_ds = self.config.optional_ds
        if not any(ds in embeddings for ds in opt_ds):
            return False, {}

        # 2. inferences for different data sources
        scores = {}
        scores_persist = {}
        for ds in embeddings:
            if ds not in self.config.models:
                continue
            scores_persist[ds] = []
            has_user = self.db.has_user(pseudonym)
            has_ds = self.db.has_data_source(pseudonym, ds)
            embedding_count = len(self.db.get_embeddings(pseudonym, ds))
            enrolling = embedding_count < self.config.models[ds][3]
            if enrolling:
                if not has_user:
                    self.db.add_user(pseudonym)
                if not has_ds:
                    self.db.add_data_source(pseudonym, ds)
                self.db.store_embedding(pseudonym, ds, embeddings[ds])
            else:
                # get reference embeddings
                ref_embeddings = self.db.get_embeddings(pseudonym, ds)
                to_inf = self.zip_embeddings(embeddings[ds], ref_embeddings, self.config.models[ds][2]).to(self.device)
                out_tensor = self.models[ds](to_inf).cpu().detach().numpy().flatten()
                scores[ds] = np.mean(out_tensor) # inner mean
                scores_persist[ds].append(out_tensor.tolist())

        if len(scores) > 0:
            fscore = self.aggregate_predictions(scores).item()
            scores_persist["overall"] = fscore
            self.submit_score(pseudonym, fscore)

        return True, scores_persist

    def is_authenticated(self, pseudonym):
        if self.config.use_conym:
            return self.conym.get_authentication_status(pseudonym, "general")
        else:
            return pseudonym in self.auth_mapping and self.auth_mapping[pseudonym] < self.config.auth_threshold

    def aggregate_predictions(self, preds):
        score = 0
        weights = 0
        for pred in preds.keys():
            score += preds[pred] * self.config.sensor_weights[pred]
            weights += self.config.sensor_weights[pred]

        return score / weights

    def zip_embeddings(self, current, baseline, count = 2):
        baseline = [baseline[k] for k in baseline]
        refs = list(itertools.combinations(baseline, count - 1))
        if len(refs) > self.config.max_inferences:
            refs = random.sample(refs, self.config.max_inferences)
        if not refs:
            raise ValueError("At least one baseline embedding is required for inference")

        output = []
        output.append(torch.tensor(current).repeat(len(refs)).reshape(len(refs), -1))
        for i in range(0, len(refs[0])):
            output.append(torch.tensor([ref[i] for ref in refs]))

        return torch.stack(output, dim = 2)

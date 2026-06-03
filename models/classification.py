import torch
import torch.nn as nn
import torch.nn.functional as F


class ClassificationModel(nn.Module):
    def __init__(self, encoding_size=128, encoding_count=2, kernel_size1=3, kernel_size2=3):
        super(ClassificationModel, self).__init__()

        self.batch_norm = nn.BatchNorm1d(num_features=encoding_size)

        # Conv layers with parameterized kernel sizes
        self.conv1 = nn.Conv1d(encoding_count, 16, kernel_size=kernel_size1, stride=1)
        self.conv2 = nn.Conv1d(16, 16, kernel_size=kernel_size2, stride=1)

        # Average Pooling (Kernel size is adjustable)
        self.avgpool = nn.AvgPool1d(kernel_size=2)  # Using 2 to be less aggressive

        # Compute the output size dynamically
        self.fc_input_size = self._get_fc_input_size(encoding_size, encoding_count, kernel_size1, kernel_size2)

        # Fully connected layers
        self.fc1 = nn.Linear(self.fc_input_size, 192)
        self.fc2 = nn.Linear(192, 32)

        # Dropout layer
        self.dropout = nn.Dropout(p=0.3)

        # Output layer
        self.logits2 = nn.Linear(32, 1)

    def _get_fc_input_size(self, encoding_size, encoding_count, kernel_size1, kernel_size2):
        """Compute the flattened size dynamically after conv and pooling layers."""
        x = torch.zeros(1, encoding_count, encoding_size)  # Dummy input
        x = self.conv1(x)
        x = self.avgpool(F.relu(x))
        x = self.conv2(x)
        x = self.avgpool(F.relu(x))
        return x.view(1, -1).size(1)

    def forward(self, x):
        x = self.batch_norm(x)
        x = x.transpose(1, 2)

        x = F.relu(self.conv1(x))
        x = self.avgpool(x)
        x = F.relu(self.conv2(x))
        x = self.avgpool(x)

        x = x.view(x.size(0), -1)

        x = F.relu(self.fc1(x))
        x = self.dropout(x)
        x = F.relu(self.fc2(x))
        x = self.dropout(x)

        x = self.logits2(x)
        x = torch.sigmoid(x)

        return x

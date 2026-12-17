# models.py
from tortoise.models import Model
from tortoise import fields
from typing import Optional


class Recording(Model):
    id = fields.IntField(pk=True)
    session_id = fields.CharField(max_length=64, index=True)  # 前端 terminal session id
    host: fields.ForeignKeyNullableRelation["Host"] = fields.ForeignKeyField(
        'models.Host',
        null=True,
        related_name='recordings'
    )
    filename = fields.CharField(max_length=255)  # cast 文件名
    size_bytes = fields.IntField(default=0)
    duration_seconds = fields.FloatField(default=0.0)
    cols = fields.IntField(default=80)
    rows = fields.IntField(default=24)
    created_at = fields.DatetimeField(auto_now_add=True)

    def __str__(self):
        return f"Recording({self.session_id})"

    class Meta:
        table = "recordings"


class SSHKey(Model):
    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=100, unique=True)  # 如 "prod-key-01"
    private_key = fields.TextField()  # 存储私钥内容
    public_key = fields.TextField(null=True)  # 可选：公钥
    passphrase = fields.CharField(max_length=200, null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    def __str__(self):
        return f"SSHKey({self.name})"


class Tag(Model):
    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=50, unique=True, index=True)  # 唯一且加索引
    description = fields.TextField(null=True)
    created_at = fields.DatetimeField(auto_now_add=True)

    # 多对多关系：一个标签可以属于多个主机
    hosts: fields.ManyToManyRelation["Host"] = fields.ManyToManyField(
        "models.Host",
        related_name="tags",
        through="host_tag",  # 中间表名
        on_delete=fields.CASCADE
    )

    def __str__(self):
        return f"Tag({self.name})"

    class Meta:
        table = "tags"


class Host(Model):
    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=100, unique=True)  # 如 "host-1"
    hostname = fields.CharField(max_length=255)
    port = fields.IntField(default=22)
    username = fields.CharField(max_length=100)

    # 认证方式（二选一）
    password = fields.CharField(max_length=200, null=True)
    ssh_key: fields.ForeignKeyNullableRelation[SSHKey] = fields.ForeignKeyField(
        'models.SSHKey',
        null=True,
        related_name='hosts'
    )

    # 元数据
    description = fields.TextField(null=True)
    enabled = fields.BooleanField(default=True)
    created_at = fields.DatetimeField(auto_now_add=True)
    updated_at = fields.DatetimeField(auto_now=True)

    # 多对多关系：一个主机可以有多个标签
    tags: fields.ManyToManyRelation[Tag]  # 反向关联已在 Tag 中定义

    def __str__(self):
        return f"Host({self.name}@{self.hostname})"

    class Meta:
        table = "hosts"

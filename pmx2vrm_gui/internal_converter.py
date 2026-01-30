"""Internal PMX to VRM converter (best-effort)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
import logging
import struct

import numpy as np
from pygltflib import (
    ACCESSOR_TYPE_SCALAR,
    ACCESSOR_TYPE_VEC2,
    ACCESSOR_TYPE_VEC3,
    ARRAY_BUFFER,
    ELEMENT_ARRAY_BUFFER,
    Accessor,
    Asset,
    Buffer,
    BufferView,
    GLTF2,
    Image,
    Material,
    Mesh,
    Node,
    PBRMetallicRoughness,
    Primitive,
    Scene,
    Texture,
    TextureInfo,
)
from pymeshio.pmx.reader import PmxReader

from pmx2vrm_gui.models import ConversionResult


logger = logging.getLogger(__name__)


@dataclass
class _BufferChunk:
    data: bytes
    buffer_view_index: int
    accessor_index: int


def _align(data: bytes, alignment: int = 4) -> bytes:
    padding = (-len(data)) % alignment
    if padding:
        return data + b"\x00" * padding
    return data


def _pack_floats(values: Iterable[float]) -> bytes:
    return struct.pack("<%sf" % len(values), *values)


def _pack_uint32(values: Iterable[int]) -> bytes:
    return struct.pack("<%sI" % len(values), *values)


def _create_accessor(
    gltf: GLTF2,
    buffer_view_index: int,
    component_type: int,
    accessor_type: str,
    count: int,
    min_vals: list[float] | None = None,
    max_vals: list[float] | None = None,
) -> int:
    accessor = Accessor(
        bufferView=buffer_view_index,
        componentType=component_type,
        count=count,
        type=accessor_type,
        min=min_vals,
        max=max_vals,
    )
    gltf.accessors.append(accessor)
    return len(gltf.accessors) - 1


def _add_buffer_view(gltf: GLTF2, data: bytes, target: int) -> int:
    blob = gltf.binary_blob() or b""
    offset = len(blob)
    gltf.set_binary_blob(blob + data)
    buffer_view = BufferView(
        buffer=0,
        byteOffset=offset,
        byteLength=len(data),
        target=target,
    )
    gltf.bufferViews.append(buffer_view)
    return len(gltf.bufferViews) - 1


def _load_pmx(path: Path):
    reader = PmxReader()
    return reader.read_from_file(str(path))


def _build_mesh(gltf: GLTF2, pmx) -> Mesh:
    positions = np.array([v.position for v in pmx.vertices], dtype=np.float32)
    normals = np.array([v.normal for v in pmx.vertices], dtype=np.float32)
    uvs = np.array([v.uv for v in pmx.vertices], dtype=np.float32)

    position_bytes = _align(_pack_floats(positions.flatten().tolist()))
    normal_bytes = _align(_pack_floats(normals.flatten().tolist()))
    uv_bytes = _align(_pack_floats(uvs.flatten().tolist()))

    position_view = _add_buffer_view(gltf, position_bytes, ARRAY_BUFFER)
    normal_view = _add_buffer_view(gltf, normal_bytes, ARRAY_BUFFER)
    uv_view = _add_buffer_view(gltf, uv_bytes, ARRAY_BUFFER)

    position_accessor = _create_accessor(
        gltf,
        position_view,
        component_type=5126,
        accessor_type=ACCESSOR_TYPE_VEC3,
        count=len(positions),
        min_vals=positions.min(axis=0).tolist(),
        max_vals=positions.max(axis=0).tolist(),
    )
    normal_accessor = _create_accessor(
        gltf,
        normal_view,
        component_type=5126,
        accessor_type=ACCESSOR_TYPE_VEC3,
        count=len(normals),
    )
    uv_accessor = _create_accessor(
        gltf,
        uv_view,
        component_type=5126,
        accessor_type=ACCESSOR_TYPE_VEC2,
        count=len(uvs),
    )

    primitives: list[Primitive] = []
    face_indices = list(pmx.faces)
    if face_indices and isinstance(face_indices[0], (list, tuple)):
        face_indices = [idx for face in face_indices for idx in face]
    index_offset = 0

    materials = _build_materials(gltf, pmx)

    for material_index, material in enumerate(materials):
        face_count = getattr(pmx.materials[material_index], "vertex_count", 0)
        if face_count == 0:
            continue
        indices = face_indices[index_offset : index_offset + face_count]
        index_offset += face_count

        index_bytes = _align(_pack_uint32(indices))
        index_view = _add_buffer_view(gltf, index_bytes, ELEMENT_ARRAY_BUFFER)
        index_accessor = _create_accessor(
            gltf,
            index_view,
            component_type=5125,
            accessor_type=ACCESSOR_TYPE_SCALAR,
            count=len(indices),
            min_vals=[min(indices)],
            max_vals=[max(indices)],
        )

        primitive = Primitive(
            attributes={
                "POSITION": position_accessor,
                "NORMAL": normal_accessor,
                "TEXCOORD_0": uv_accessor,
            },
            indices=index_accessor,
            material=material,
        )
        primitives.append(primitive)

    return Mesh(primitives=primitives)


def _build_materials(gltf: GLTF2, pmx) -> list[int]:
    materials: list[int] = []
    for material in pmx.materials:
        texture_index = None
        if material.texture_index >= 0 and material.texture_index < len(pmx.textures):
            texture_path = pmx.textures[material.texture_index]
            if texture_path:
                image = Image(uri=texture_path)
                gltf.images.append(image)
                texture = Texture(source=len(gltf.images) - 1)
                gltf.textures.append(texture)
                texture_index = len(gltf.textures) - 1

        gltf_material = Material(name=material.name)
        if texture_index is not None:
            gltf_material.pbrMetallicRoughness = PBRMetallicRoughness(
                baseColorTexture=TextureInfo(index=texture_index)
            )
        gltf.materials.append(gltf_material)
        materials.append(len(gltf.materials) - 1)
    return materials


def _build_nodes(gltf: GLTF2, pmx, mesh_index: int) -> None:
    node = Node(name=pmx.header.name, mesh=mesh_index)
    gltf.nodes.append(node)
    gltf.scenes.append(Scene(nodes=[0]))
    gltf.scene = 0


def _attach_vrm_extension(gltf: GLTF2, pmx) -> None:
    gltf.extensionsUsed = gltf.extensionsUsed or []
    if "VRM" not in gltf.extensionsUsed:
        gltf.extensionsUsed.append("VRM")

    vrm_meta = {
        "title": pmx.header.name,
        "version": "1.0",
        "author": pmx.header.comment or "unknown",
        "allowedUserName": "OnlyAuthor",
        "violentUssageName": "Disallow",
        "sexualUssageName": "Disallow",
        "commercialUssageName": "Disallow",
        "otherPermissionUrl": "",
    }

    gltf.extensions = gltf.extensions or {}
    gltf.extensions["VRM"] = {
        "meta": vrm_meta,
        "humanoid": {"humanBones": []},
        "firstPerson": {"firstPersonBone": -1},
        "blendShapeMaster": {"blendShapeGroups": []},
        "secondaryAnimation": {
            "colliderGroups": [],
            "boneGroups": [],
        },
    }


def convert_pmx_to_vrm(input_path: Path, output_path: Path) -> ConversionResult:
    logger.info("Internal conversion started: %s", input_path)
    try:
        pmx = _load_pmx(input_path)
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to load PMX")
        return ConversionResult(False, f"PMXの読み込みに失敗しました: {exc}")

    if not pmx.vertices or not pmx.faces:
        return ConversionResult(False, "PMXに頂点または面情報がありません。")

    gltf = GLTF2(asset=Asset(version="2.0"))
    gltf.buffers = [Buffer(byteLength=0)]
    gltf.bufferViews = []
    gltf.accessors = []
    gltf.materials = []
    gltf.meshes = []
    gltf.nodes = []
    gltf.scenes = []
    gltf.images = []
    gltf.textures = []

    mesh = _build_mesh(gltf, pmx)
    gltf.meshes.append(mesh)
    _build_nodes(gltf, pmx, mesh_index=0)
    _attach_vrm_extension(gltf, pmx)

    gltf.buffers[0].byteLength = len(gltf.binary_blob())

    try:
        gltf.save_binary(str(output_path))
    except Exception as exc:  # noqa: BLE001
        logger.exception("Failed to write VRM")
        return ConversionResult(False, f"VRMの書き込みに失敗しました: {exc}")

    return ConversionResult(True, "内部コンバータで変換が完了しました。", output_path)

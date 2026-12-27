#include <metal_stdlib>
using namespace metal;

struct SnowPoint {
    float4 position [[position]];
    float size [[point_size]];
    float radius;
    float opacity;
};

// Match BlossomSnowfall's 112-unit illustration space. The composer clips the
// entire stack to the live petal contour after compositing the terrain.
vertex SnowPoint snowVertex(uint id [[vertex_id]], constant float4& snow [[buffer(0)]],
                            constant float4& canvas [[buffer(1)]]) {
    float seed = float(id + 1) * 2.399963f;
    float depth = 0.5f + 0.5f * sin(seed * 7.1f);
    float angle = seed + snow.y * (0.4f + depth);
    float band = fract(seed * 1.713f + snow.y * (0.09f + depth * 0.1f));
    float x = 45.0f * cos(angle) * (0.55f + 0.45f * cos(seed * 2.0f));
    float height = sqrt(52.0f * 52.0f - x * x);
    float y = 24.0f - (height + 21.0f) * (1.0f - band) * (0.12f + 0.88f * snow.x)
              + 3.0f * sin(angle * 3.0f);
    float2 position = float2(x, y) + snow.zw * (0.45f + 0.55f * depth);
    float clearance = saturate((length(position) - 16.0f) / 8.0f);
    float fade = saturate(min(band, 1.0f - band) * 10.0f) * clearance;
    float radius = (0.52f + depth * 0.92f) * canvas.z * 0.5f;
    float opacity = (0.38f + depth * 0.62f) * fade * canvas.w;
    return { float4(position * float2(1, -1) / canvas.xy, 0, 1),
             radius * 2.0f + 1.0f, radius, opacity };
}

fragment half4 snowFragment(SnowPoint in [[stage_in]], float2 uv [[point_coord]]) {
    float distance = length(uv - 0.5f) * (in.radius * 2.0f + 1.0f);
    return half4(in.opacity * saturate(in.radius + 0.5f - distance));
}

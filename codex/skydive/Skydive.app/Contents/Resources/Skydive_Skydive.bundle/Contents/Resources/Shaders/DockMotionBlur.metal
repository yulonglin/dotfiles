#include <metal_stdlib>
using namespace metal;

// Postprocessing only. Both passes operate on premultiplied pixels from
// Skydive's original BlossomSurface without changing any of its lighting.
struct Fullscreen {
    float4 position [[position]];
    float2 uv;
};

vertex Fullscreen dockFullscreen(uint id [[vertex_id]]) {
    float2 uv = float2((id << 1u) & 2u, id & 2u);
    return Fullscreen{float4(2.0f * uv.x - 1.0f, 1.0f - 2.0f * uv.y, 0, 1), uv};
}

fragment half4 dockShutter(Fullscreen in [[stage_in]], texture2d<half> source [[texture(0)]],
                           constant float2& shutter [[buffer(0)]]) {
    constexpr sampler s(coord::normalized, address::clamp_to_zero, filter::linear);
    const half4 center = source.sample(s, in.uv);
    if (all(shutter == 0)) return center;
    // Twenty-one centered, smoothly tapered taps. Keeping a little of the
    // middle exposure preserves the internal glint as the silhouette travels.
    float4 sum = float4(center);
    float weight = 1.0f;
    for (int i = 1; i <= 10; ++i) {
        const float t = float(i) / 10.0f;
        const float w = 1.0f - 0.9f * t * t;
        const float2 offset = shutter * (0.5f * t);
        sum += w * (float4(source.sample(s, in.uv + offset)) +
                    float4(source.sample(s, in.uv - offset)));
        weight += 2.0f * w;
    }
    return mix(half4(sum / weight), center, half(0.125));
}

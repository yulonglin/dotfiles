#include <metal_stdlib>
using namespace metal;

struct BlossomUniforms {
    float4 viewport; // Canvas size and resting center, in top-left points.
    float4 lens;     // Rest size, blossom progress, voice level.
    float4 motion;   // Integrated speech phase, sectors, rings, optical density multiplier.
    float4 center;   // Displaced center, measured microphone level, rim light strength.
    float4 lighting; // Inward rim reach, static rim light, neutral pulse, whole-material contrast.
    float4 highlightX; // Four fixed directions in local material coordinates, stored per axis.
    float4 highlightY;
    float4 neutralWeights;
    float4 voiceWeights;
    float4 highlightShape; // Angular half-width, angular feather, inward softness, speech response.
    float saturation;
    float breathScale;
    float flight;
    float clearBlend;
    float4 tint;
};

struct BlossomVertex {
    float4 position [[position]];
    float3 normal;
    float2 materialPoint;
    float radius;
};

struct Meridian {
    float2 rest;
};

static Meridian meridian(float2 rim, constant BlossomUniforms& u) {
    Meridian m;
    m.rest = rim.xy - u.viewport.zw;
    return m;
}

static float2 restPoint(Meridian m, float r, constant BlossomUniforms& u) {
    float shortRadius = 0.5f * min(u.lens.x, u.lens.y);
    float2 spine = max(0.5f * u.lens.xy - shortRadius, 0.0f);
    // In a long capsule most meridians rise from the nearest point on the medial
    // axis. Pulling an end then bends its own shoulder without folding a triangle
    // across the length of the bar. Only the central rings converge on the hub.
    float weight = (1.0f - r) * smoothstep(0.0f, 0.32f, r) * (1.0f - u.lens.z);
    return m.rest * r + clamp(m.rest, -spine, spine) * weight;
}

static float3 surfacePoint(Meridian m, float r, constant BlossomUniforms& u) {
    float shortRadius = 0.5f * min(u.lens.x, u.lens.y);
    float2 p = restPoint(m, r, u);
    float2 spine = max(0.5f * u.lens.xy - shortRadius, 0.0f);
    float rimDepth = max(0.001f, length(m.rest - clamp(m.rest, -spine, spine)));
    float capsuleRadius = saturate(length(p - clamp(p, -spine, spine)) / rimDepth);
    float cap = (sqrt(1.0f - 0.96f * capsuleRadius * capsuleRadius) - 0.2f) / 0.8f;
    float capsuleHeight = 0.15f * cap;
    // The closed blossom is one level face. Its last few rings form a shallow bevel
    // that narrows or widens with the live contour when a petal takes an impact.
    float bevel = saturate((r - 0.86f) / 0.14f);
    float platterHeight = 0.034f * (1.0f - bevel * bevel);
    float height = mix(capsuleHeight, platterHeight, smoothstep(0.0f, 1.0f, u.lens.z));
    return float3(p, shortRadius * height);
}

vertex BlossomVertex blossomVertex(uint id [[vertex_id]], device const float4* rim [[buffer(0)]],
                                    constant BlossomUniforms& u [[buffer(1)]]) {
    uint sectors = uint(u.motion.y);
    uint rings = uint(u.motion.z);
    uint sector = id == 0 ? 0 : ((id - 1) / rings) % sectors;
    float fraction = id == 0 ? 0.0f : float(1 + (id - 1) % rings) / float(rings);
    float r = 1.0f - pow(1.0f - fraction, 1.35f);
    Meridian m = meridian(rim[sector].xy, u);
    float3 p = surfacePoint(m, r, u);
    float3 normal = float3(0, 0, 1);
    if (id != 0) {
        Meridian before = meridian(rim[(sector + sectors - 1) % sectors].xy, u);
        Meridian after = meridian(rim[(sector + 1) % sectors].xy, u);
        float3 tangent = surfacePoint(after, r, u) - surfacePoint(before, r, u);
        float3 radial = surfacePoint(m, min(1.0f, r + 0.001f), u)
                      - surfacePoint(m, max(0.0f, r - 0.001f), u);
        float3 area = cross(radial, tangent);
        if (dot(area, area) > 1e-15f) {
            normal = normalize(area) * (area.z >= 0.0f ? 1.0f : -1.0f);
        }
    }
    // Let the interior breathe while the outer ring stays on the native glass path.
    float scale = mix(u.breathScale, 1.0f, smoothstep(0.76f, 1.0f, r));
    float2 uv = (u.center.xy + p.xy * scale) / max(u.viewport.xy, 1.0f);
    BlossomVertex out;
    out.position = float4(uv.x * 2.0f - 1.0f, 1.0f - uv.y * 2.0f, 0.0f, 1.0f);
    out.normal = normal;
    // Carry the pigment along each stretched meridian in its resting coordinates.
    Meridian pigment = meridian(rim[sector].zw, u);
    out.materialPoint = 2.0f * restPoint(pigment, r, u) / max(u.lens.xy, 1.0f);
    out.radius = r;
    return out;
}

static float3 hueToRGB(float hue) {
    return saturate(abs(fract(hue + float3(0, 2.0f / 3.0f, 1.0f / 3.0f)) * 6.0f - 3.0f) - 1.0f);
}

struct PigmentSample {
    float light;
    float hueDegrees;
};

static float2 twistPool(float2 p, float turn) {
    float c;
    float s = sincos(turn * saturate(1.0f - dot(p, p)), c);
    return float2(c * p.x - s * p.y, s * p.x + c * p.y);
}

static PigmentSample pigmentCurrent(float2 uv, float radius, float phase, float voice, float speech, float response) {
    float flow = voice * (1.0f - smoothstep(0.49f, 0.76f, radius));
    float drive = smoothstep(0.02f, 0.70f, speech) * flow * response;
    float2 upper = uv - float2(0.13f, -0.40f);
    float2 lower = uv - float2(-0.09f, 0.34f);
    float hueDegrees = 0.0f;
    if (flow > 0.0f && phase != 0.0f) {
        float2 cosine;
        float2 sine = sincos(float2(0.97f, 0.72f) * phase, cosine);
        upper -= flow * float2(0.23f * sine.x, 0.15f * (1.0f - cosine.x));
        lower -= flow * float2(0.16f * (1.0f - cosine.y), 0.20f * sine.y);
        upper = twistPool(upper, 1.10f * flow * sine.x);
        lower = twistPool(lower, -1.35f * flow * sine.y);
        // Neighboring hues travel on the flanks of the two pools, independently of their bright centers.
        float2 crest = (upper - float2(-0.16f, 0.15f)) * float2(4.0f, 3.2f);
        float2 pocket = (lower - float2(0.20f, -0.13f)) * float2(3.4f, 4.0f);
        hueDegrees = (0.78f * flow + 0.48f * drive) * (14.0f * sine.y * exp2(-dot(pocket, pocket))
                             - 13.0f * sine.x * exp2(-dot(crest, crest)));
    }
    upper = float2(1.17f * (upper.x + 0.26f * upper.y), 1.60f * upper.y);
    lower = float2(1.58f * (lower.x - 0.22f * lower.y), 1.48f * lower.y);
    float light = exp2(-2.0f * dot(upper, upper));
    float depth = exp2(-2.0f * dot(lower, lower));
    // With phase held at zero for Reduce Motion, a syllable changes local contrast only.
    float faceLight = 0.56f - 0.11f * uv.y + (0.40f + 0.12f * drive) * light
                      - (0.51f + 0.12f * drive) * depth;
    return PigmentSample{saturate(faceLight), hueDegrees};
}

static float3 transmittedColor(float3 accent, float saturation, PigmentSample pigment, float platter) {
    float current = pigment.light;
    float value = max(accent.r, max(accent.g, accent.b));
    float chroma = value - min(accent.r, min(accent.g, accent.b));
    if (chroma < 0.001f) {
        float graphite = mix(0.26f + 0.65f * value, 0.48f + 0.49f * value, current);
        return float3(mix(0.68f, graphite, mix(0.52f, 1.0f, platter)));
    }
    float h = value == accent.r ? (accent.g - accent.b) / chroma
            : value == accent.g ? 2.0f + (accent.b - accent.r) / chroma
                                : 4.0f + (accent.r - accent.g) / chroma;
    h = fract(h / 6.0f);
    float blue = 1.0f - smoothstep(0.02f, 0.11f, abs(fract(h - 224.0f / 360.0f + 0.5f) - 0.5f));
    float shift = mix(mix(2.0f, -3.0f, current), mix(-7.0f, -21.0f, current), blue);
    float3 hue = hueToRGB(h + (shift + pigment.hueDegrees) / 360.0f);
    // Give all chromatic accents the same face light, particularly the bright green token.
    float hueLuma = dot(hue, float3(0.2126f, 0.7152f, 0.0722f));
    float bluePool = blue * platter;
    float faceLight = mix(mix(0.55f, 0.46f, platter) - 0.059f * bluePool,
                          0.68f + 0.012f * bluePool, current);
    // Preserve the light level of the preset accents while allowing darker custom tints.
    faceLight *= mix(0.54f, 1.0f, smoothstep(0.0f, 0.68f, value));
    float dye = (chroma / value) * mix(0.68f + 0.31f * bluePool, 0.53f + 0.26f * bluePool, current)
                * mix(0.64f, 1.0f, platter);
    return saturate(faceLight + (hue - hueLuma) * dye * saturation);
}

fragment half4 blossomFragment(BlossomVertex in [[stage_in]], constant BlossomUniforms& u [[buffer(1)]]) {
    float3 n = normalize(in.normal);
    float3 view = float3(0, 0, 1);
    float platter = smoothstep(0.0f, 1.0f, u.lens.z);
    float3 refraction = refract(-view, n, 1.0f / 1.47f);
    float2 samplePoint = in.materialPoint + refraction.xy * mix(0.09f, 0.035f, platter);
    float voice = saturate(u.lens.w);
    float speech = u.center.z * voice;
    PigmentSample current = pigmentCurrent(samplePoint, in.radius, u.motion.x, voice, speech, u.highlightShape.w);
    const float3 accent = float3(53, 102, 240) / 255.0f;
    float3 tint = transmittedColor(accent, u.saturation, current, platter);
    float3 idleFace = transmittedColor(float3(0), 1.0f, current, platter);
    float3 transmitted = mix(idleFace, tint, voice);

    float bevelLight = dot(n.xy, float2(-0.48f, -0.88f));
    float reach = 0.22f + 0.78f * clamp(u.lighting.x, 0.0f, 4.0f);
    float rimRadius = 1.0f - (1.0f - in.radius) / reach;
    float frostStart = mix(0.70f, 0.57f, platter);
    float frost = smoothstep(frostStart, 0.98f, rimRadius);
    float rimSilver = 0.785f - 0.061f * in.materialPoint.y;
    float coolLight = voice * saturate(u.saturation);
    float3 shoulder = rimSilver + coolLight * float3(-0.050f, 0.006f, 0.096f);
    // Let the current accent show through the lower shoulder, with the outer lip still mostly neutral.
    float lowerArc = platter * smoothstep(0.76f, 0.87f, in.radius) * smoothstep(0.12f, 0.70f, in.materialPoint.y);
    float transmission = lowerArc * mix(0.80f, 0.15f, smoothstep(0.84f, 0.96f, in.radius));
    shoulder = mix(shoulder, mix(float3(1), transmitted, 0.75f), coolLight * transmission);
    float3 face = mix(transmitted, shoulder, frost * mix(0.96f, 0.89f, platter));
    // A broad transmitted highlight rolls into a narrower, cooler lip on the same mesh.
    float lip = smoothstep(0.88f, 0.975f, rimRadius);
    float innerRim = smoothstep(0.73f, 0.85f, rimRadius) * (1.0f - lip);
    face = mix(face, float3(0.96f), 0.24f * platter * innerRim);
    face -= platter * lip * (float3(0.045f) + coolLight * float3(0.0f, 0.015f, -0.009f));
    // Light spreads farther across the left shoulder. The deeper central pool remains visible through it.
    float2 falloff = (samplePoint - float2(-0.56f, -0.24f)) * float2(2.2f, 0.88f);
    float scatter = 0.44f * platter * exp2(-2.0f * dot(falloff, falloff))
                  * smoothstep(0.32f, 0.67f, rimRadius) * (1.0f - frost);
    float3 sky = float3(0.96f) + coolLight * float3(-0.014f, 0.0f, 0.04f);
    float3 lit = mix(face, sky, scatter) + 0.024f * bevelLight;
    float rimStrength = clamp(u.lighting.y, 0.0f, 4.0f);
    float3 lumaWeights = float3(0.2126f, 0.7152f, 0.0722f);
    // Above full illumination, raise only the reflected luminance. Extrapolating RGB
    // through a neutral shoulder would introduce the complement of the chosen accent.
    float rimBoost = max(0.0f, rimStrength - 1.0f) * dot(lit - transmitted, lumaWeights);
    float3 srgb = saturate(mix(transmitted, lit, min(1.0f, rimStrength)) + rimBoost);
    float neutralGain = clamp(u.lighting.z, 0.0f, 8.0f) * mix(1.0f, 0.24f, voice);
    float voiceGain = clamp(u.center.w, 0.0f, 4.0f) * voice;
    if ((neutralGain > 0.0f || voiceGain > 0.0f) && in.radius > 0.20f) {
        float2 direction = in.materialPoint / max(length(in.materialPoint), 0.001f);
        float4 facing = direction.x * u.highlightX + direction.y * u.highlightY;
        float4 distance2 = max(0.0f, 2.0f - 2.0f * facing);
        float width = u.highlightShape.x, feather = u.highlightShape.y, softness = u.highlightShape.z;
        float core = max(0.01f, width - 0.65f * feather), edge = width + 0.75f * feather;
        float4 crestMask = 1.0f - smoothstep(core * core, edge * edge, distance2);
        float spillCore = max(0.01f, width - feather);
        float spillEdge = width + 0.08f + 1.6f * feather;
        float4 spillMask = 1.0f - smoothstep(spillCore * spillCore, spillEdge * spillEdge, distance2);

        // Spread changes the angular footprint. Softness also lets the crest bleed inward;
        // the light is attached to material coordinates as the rim stretches and recoils.
        float crestBand = smoothstep(0.855f - 0.075f * softness, 0.89f, in.radius)
                        * (1.0f - smoothstep(0.933f, 0.955f + 0.018f * softness, in.radius));
        float spillBand = smoothstep(0.80f - 0.285f * softness, 0.865f - 0.060f * softness, in.radius)
                        * (1.0f - smoothstep(0.875f, 0.957f + 0.014f * softness, in.radius))
                        * smoothstep(0.20f, 0.48f, in.radius);
        if (neutralGain > 0.0f) {
            float energy = 0.82f * crestBand * dot(crestMask, u.neutralWeights)
                         + (0.32f + 0.16f * softness) * spillBand * dot(spillMask, u.neutralWeights);
            float reflection = 1.0f - exp2(-neutralGain * energy);
            srgb += (1.0f - max(srgb.r, max(srgb.g, srgb.b))) * reflection;
        }
        if (voiceGain > 0.0f) {
            float syllable = smoothstep(0.02f, 0.75f, speech) * u.highlightShape.w;
            float reflection = voiceGain * crestBand * dot(crestMask, u.voiceWeights) * (0.26f + 0.48f * syllable);
            float caustic = voiceGain * spillBand * dot(spillMask, u.voiceWeights) * (0.11f + 0.25f * syllable);
            srgb = mix(srgb, mix(float3(1), tint, 0.25f), saturate(caustic));
            srgb = mix(srgb, mix(float3(1), tint, 0.07f), saturate(reflection));
        }
    }
    // Scale luminance around display mid-gray before associating alpha; keep the accent's chroma.
    float luma = dot(srgb, lumaWeights);
    srgb = saturate(srgb + (luma - 0.5f) * (clamp(u.lighting.w, 0.0f, 4.0f) - 1.0f));
    float opacity = mix(0.61f, 0.69f, platter) + 0.018f * smoothstep(frostStart, 0.98f, in.radius) - 0.095f * lowerArc;
    float intensity = clamp(u.motion.w, 0.0f, 2.0f);
    opacity = intensity <= 1.0f ? opacity * intensity : mix(opacity, 0.94f, intensity - 1.0f);
    float coverage = saturate((1.0f - in.radius) / max(0.0001f, fwidth(in.radius)) + 0.5f);
    // Diffuse transmission inside the mesh boundary, back to full density before the inner shoulder.
    float diffusion = smoothstep(0.0f, mix(0.018f, 0.029f, platter), 1.0f - in.radius);
    float alpha = opacity * coverage * mix(0.06f, 1.0f, diffusion);
    if (u.flight > 0.5f) {
        // The layer is tagged sRGB. Associate the final display color after shading, including at AA edges.
        if (u.clearBlend > 0.5f) {
            float light = dot(srgb, float3(0.21f, 0.72f, 0.07f));
            float highlight = 0.20f + 0.70f * pow(saturate((light - 0.36f) / 0.60f), 3.0f);
            return half4(half3(float3(highlight, 0, highlight * 0.72f) * alpha), half(alpha));
        }
        if (u.tint.w > 0.5f) {
            float light = saturate(dot(srgb, float3(0.21f, 0.72f, 0.07f)));
            float3 color = u.tint.w > 1.5f
                ? mix(u.tint.rgb * 0.18f, u.tint.rgb, light)
                : mix(u.tint.rgb, float3(1.0f), light);
            return half4(half3(color * alpha), half(alpha));
        }
    }
    // The header fades this translucent pigment into the field as the petals flatten.
    return half4(half3(srgb * alpha), half(alpha));
}

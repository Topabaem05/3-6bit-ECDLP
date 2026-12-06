//! Pillar 1: Independent Carbon 64-bit Bit-Sliced Reversible Verifier (Zig 0.13)
//! Processes 64 computational basis states per bitwise instruction.
const std = @import("std");

pub const OpKind = enum { X, CX, CCX, MARG, PERES, C3X };
pub const Gate = struct { op: OpKind, q0: u4, q1: u4 = 0, q2: u4 = 0, q3: u4 = 0 };

pub fn runBitSliced64(planes: *[8]u64, gates: []const Gate) void {
    for (gates) |g| {
        switch (g.op) {
            .X => planes[g.q0] = ~planes[g.q0],
            .CX => planes[g.q1] ^= planes[g.q0],
            .CCX, .MARG => planes[g.q2] ^= (planes[g.q0] & planes[g.q1]),
            .PERES => {
                planes[g.q2] ^= (planes[g.q0] & planes[g.q1]);
                planes[g.q1] ^= planes[g.q0];
            },
            .C3X => planes[g.q3] ^= (planes[g.q0] & planes[g.q1] & planes[g.q2]),
        }
    }
}

test "Carbon Pillar 1: F_11 12-gate minimal inverter exhaustive bit-sliced check" {
    const f11_gates = [_]Gate{
        .{ .op = .X, .q0 = 1 }, .{ .op = .X, .q0 = 2 },
        .{ .op = .CCX, .q0 = 1, .q1 = 2, .q2 = 3 },
        .{ .op = .CX, .q0 = 0, .q1 = 1 }, .{ .op = .X, .q0 = 3 },
        .{ .op = .CCX, .q0 = 1, .q1 = 3, .q2 = 0 },
        .{ .op = .CX, .q0 = 3, .q1 = 2 }, .{ .op = .CX, .q0 = 0, .q1 = 1 },
        .{ .op = .CCX, .q0 = 1, .q1 = 2, .q2 = 3 },
        .{ .op = .X, .q0 = 1 }, .{ .op = .X, .q0 = 2 }, .{ .op = .X, .q0 = 3 },
    };
    var planes = [_]u64{ 0xAAAAAAAAAAAAAAAA, 0xCCCCCCCCCCCCCCCC, 0xF0F0F0F0F0F0F0F0, 0xFF00FF00FF00FF00, 0, 0, 0, 0 };
    runBitSliced64(&planes, &f11_gates);
    var x: u6 = 1;
    while (x < 11) : (x += 1) {
        var y: u32 = 0;
        inline for (0..4) |q| {
            if (((planes[q] >> x) & 1) == 1) y |= (@as(u32, 1) << @intCast(q));
        }
        try std.testing.expectEqual(@as(u32, 1), (@as(u32, x) * y) % 11);
    }
}

package com.trace.github.api.dto;

import java.util.List;

public record PageResult<T>(List<T> items, int page, int perPage, boolean hasNext) {}
